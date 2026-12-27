import os
from typing import Any, Dict, Optional
import httpx
from auth.jwt_auth import require_user_token

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")


class CommerceAPIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Commerce API error ({status_code}): {detail}")


async def call_commerce_api(
    method: str,
    path: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    require_auth: bool = True,
) -> Any:
    headers: Dict[str, str] = {"Accept": "application/json"}
    if require_auth:
        token = require_user_token()
        headers["Authorization"] = f"Bearer {token}"

    clean_params = {k: v for k, v in (params or {}).items() if v is not None}
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=15.0) as client:
        resp = await client.request(
            method=method.upper(),
            url=path,
            params=clean_params,
            json=json_body,
            headers=headers,
        )

    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text
        raise CommerceAPIError(resp.status_code, str(detail))

    if resp.status_code == 204 or not resp.content:
        return {"status": "ok"}
    return resp.json()
