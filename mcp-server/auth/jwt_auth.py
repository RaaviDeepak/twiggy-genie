import contextvars
import os
from typing import Optional
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

current_bearer_token: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_bearer_token", default=None
)

SECRET_KEY = os.getenv("SECRET_KEY", "twiggy-genie-dev-secret-key-change-in-production-32chars")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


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
    """Validate and return the authenticated user's JWT token."""
    token = current_bearer_token.get()
    if not token:
        raise PermissionError(
            "Authentication required: provide a valid 'Authorization: Bearer <jwt_token>' header."
        )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[JWT_ALGORITHM])
        if not payload.get("sub"):
            raise PermissionError("Invalid authentication token: missing subject.")
    except JWTError as exc:
        raise PermissionError(f"Invalid or expired authentication token: {exc}") from exc
    return token
