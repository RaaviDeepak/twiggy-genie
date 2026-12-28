import contextvars
import os
import time
from collections import defaultdict
from typing import Dict, List, Optional
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

current_bearer_token: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_bearer_token", default=None
)

SECRET_KEY = os.getenv("SECRET_KEY", "twiggy-genie-dev-secret-key-change-in-production-32chars")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
MCP_RATE_LIMIT_PER_MIN = int(os.getenv("MCP_RATE_LIMIT_PER_MIN", "120"))

_user_call_timestamps: Dict[str, List[float]] = defaultdict(list)


class BearerAuthMiddleware(BaseHTTPMiddleware):
    """Extracts Bearer JWT token from Authorization header into a request-scoped ContextVar."""

    async def dispatch(self, request: Request, call_next):
        auth_header = request.headers.get("authorization") or request.headers.get("Authorization") or ""
        token: Optional[str] = None
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
        ctx_token = current_bearer_token.set(token)
        try:
            return await call_next(request)
        finally:
            current_bearer_token.reset(ctx_token)


def require_user_token() -> str:
    """Validate and return the authenticated user's access JWT token with rate-limit check."""
    token = current_bearer_token.get()
    if not token:
        raise PermissionError(
            "Authentication required: provide a valid 'Authorization: Bearer <jwt_token>' header."
        )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[JWT_ALGORITHM])
        sub = payload.get("sub")
        if not sub:
            raise PermissionError("Invalid authentication token: missing subject.")
        if payload.get("type", "access") != "access":
            raise PermissionError("Invalid token type: access token required.")
    except JWTError as exc:
        raise PermissionError(f"Invalid or expired authentication token: {exc}") from exc

    now = time.time()
    recent = [ts for ts in _user_call_timestamps[str(sub)] if now - ts < 60.0]
    if len(recent) >= MCP_RATE_LIMIT_PER_MIN:
        raise PermissionError("MCP rate limit exceeded. Please slow down.")
    recent.append(now)
    _user_call_timestamps[str(sub)] = recent
    return token
