import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.api import admin, auth, cart, chat, orders, restaurants, users
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging_config import configure_logging
from app.middleware.security import SecurityAndContextMiddleware
from app.models import Restaurant
from app.services.order_simulator import run_order_simulator_loop
from dataset.seed import DEFAULT_EXTRACTED_DIR, run_seed

configure_logging()
settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        has_restaurants = db.query(Restaurant.id).first() is not None
    finally:
        db.close()

    if not has_restaurants and DEFAULT_EXTRACTED_DIR.exists():
        run_seed(DEFAULT_EXTRACTED_DIR)

    sim_task = asyncio.create_task(run_order_simulator_loop())
    try:
        yield
    finally:
        sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-Powered Food Ordering Platform Commerce Backend (v1)",
    version="1.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(SecurityAndContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(admin.router)
app.include_router(chat.router)


@app.get("/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "twiggy-commerce-api", "version": "1.1.0"}


@app.get("/ready", tags=["Health"])
def readiness_check():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        rest_count = db.query(Restaurant.id).count()
        return {"status": "ready", "database": "connected", "restaurants": rest_count}
    finally:
        db.close()
