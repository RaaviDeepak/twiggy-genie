import os
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register_and_login(client: TestClient, email: str, password: str = "TestPass@123") -> str:
    res = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Test User", "password": password, "default_city": "Bengaluru"},
    )
    if res.status_code == 201:
        return res.json()["access_token"]
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_health(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_restaurant_and_menu_discovery(client: TestClient):
    res = client.get("/api/restaurants?city=Bengaluru&is_open=true")
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    assert all(r["city"] == "Bengaluru" and r["is_open"] is True for r in data)

    r001 = client.get("/api/restaurants/R001")
    assert r001.status_code == 200
    assert r001.json()["id"] == "R001"
    assert len(r001.json()["menu_items"]) == 25

    spicy_veg = client.get(
        "/api/menu/search?city=Bengaluru&veg_type=veg&min_spice=3&max_price=300&exclude_allergens=peanut"
    )
    assert spicy_veg.status_code == 200
    items = spicy_veg.json()
    assert len(items) > 0
    for item in items:
        assert item["veg_type"] == "veg"
        assert item["spice_level"] >= 3
        assert item["price"] <= 300
        assert "peanut" not in item["allergens"]


def test_cart_order_and_user_isolation(client: TestClient):
    token_a = _register_and_login(client, "usera@twiggygenie.in")
    token_b = _register_and_login(client, "userb@twiggygenie.in")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Clear cart A first
    client.delete("/api/cart", headers=headers_a)

    # Add D0001 (from R001)
    add_res = client.post("/api/cart/items", json={"menu_item_id": "D0001", "quantity": 2}, headers=headers_a)
    assert add_res.status_code == 200
    cart_a = add_res.json()
    assert len(cart_a["items"]) == 1
    assert cart_a["items"][0]["menu_item_id"] == "D0001"
    assert cart_a["items"][0]["quantity"] == 2
    assert cart_a["pricing"]["subtotal"] > 0
    assert cart_a["pricing"]["total_amount"] >= cart_a["pricing"]["subtotal"]

    # User B's cart must be empty (user isolation)
    cart_b = client.get("/api/cart", headers=headers_b).json()
    assert len(cart_b["items"]) == 0

    # Checkout validation
    chk = client.post("/api/orders/checkout", json={}, headers=headers_a)
    assert chk.status_code == 200
    assert chk.json()["valid"] is True

    # Place order without confirmation must fail
    fail_order = client.post("/api/orders", json={"confirmed": False}, headers=headers_a)
    assert fail_order.status_code == 400

    # Place order with confirmation
    ok_order = client.post("/api/orders", json={"confirmed": True, "payment_method": "UPI_MOCK"}, headers=headers_a)
    assert ok_order.status_code == 201
    order_id = ok_order.json()["id"]
    assert ok_order.json()["status"] == "Pending"

    # Track order as User A
    trk = client.get(f"/api/orders/{order_id}/track", headers=headers_a)
    assert trk.status_code == 200
    assert trk.json()["order_id"] == order_id
    assert trk.json()["is_simulated_delivery"] is True

    # User B cannot access User A's order
    forbidden = client.get(f"/api/orders/{order_id}", headers=headers_b)
    assert forbidden.status_code == 404

    # Cancel order as User A
    cancel_res = client.post(f"/api/orders/{order_id}/cancel", headers=headers_a)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "Cancelled"
