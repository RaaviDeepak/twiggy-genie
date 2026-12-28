import sys
from pathlib import Path
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import create_access_token
from app.main import app


def test_security_auth_refresh_and_rbac():
    with TestClient(app) as client:
        # 1. Unauthenticated request blocked
        assert client.get("/api/v1/cart").status_code == 401
        assert client.get("/api/v1/admin/analytics").status_code == 401

        # 2. Invalid JWT rejected
        assert client.get("/api/v1/cart", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

        # 3. Customer login + token refresh rotation
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "demo@twiggygenie.in", "password": "Demo@1234"},
        )
        assert login.status_code == 200
        data = login.json()
        access_1 = data["access_token"]
        refresh_1 = data["refresh_token"]

        # Customer blocked from admin endpoint (RBAC)
        assert (
            client.get("/api/v1/admin/analytics", headers={"Authorization": f"Bearer {access_1}"}).status_code == 403
        )

        # Refresh token rotation works
        ref_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
        assert ref_res.status_code == 200
        refresh_2 = ref_res.json()["refresh_token"]
        assert refresh_2 != refresh_1

        # Reusing rotated refresh token must fail
        reuse_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
        assert reuse_res.status_code == 401

        # 4. Admin login succeeds on admin analytics
        admin_login = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@twiggygenie.in", "password": "Admin@1234"},
        )
        assert admin_login.status_code == 200
        admin_token = admin_login.json()["access_token"]
        adm_res = client.get("/api/v1/admin/analytics", headers={"Authorization": f"Bearer {admin_token}"})
        assert adm_res.status_code == 200
        assert adm_res.json()["total_restaurants"] >= 120
