import sys
from pathlib import Path
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from app.services.order_simulator import advance_orders_once


def test_order_simulator_full_lifecycle():
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "demo@twiggygenie.in", "password": "Demo@1234"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        client.delete("/api/v1/cart", headers=headers)
        client.post("/api/v1/cart/items", json={"menu_item_id": "D0001", "quantity": 1}, headers=headers)
        order_res = client.post("/api/v1/orders", json={"confirmed": True}, headers=headers)
        assert order_res.status_code == 201
        order_id = order_res.json()["id"]
        assert order_res.json()["status"] == "PENDING"

        expected_stages = [
            "CONFIRMED",
            "PREPARING",
            "READY_FOR_PICKUP",
            "PICKED_UP",
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        ]
        for stage in expected_stages:
            advance_orders_once()
            trk = client.get(f"/api/v1/orders/{order_id}/track", headers=headers).json()
            assert trk["status"] == stage
            assert trk["is_simulated_delivery"] is True
