import sys
import uuid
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


def _register_and_login(client: TestClient, email: str, password: str = "TestPass@123") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test User", "password": password, "default_city": "Bengaluru"},
    )
    if res.status_code == 201:
        return res.json()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()


def test_health_and_readiness(client: TestClient):
    h1 = client.get("/health")
    h2 = client.get("/api/v1/health")
    r = client.get("/ready")
    assert h1.status_code == 200
    assert h2.status_code == 200
    assert r.status_code == 200
    assert r.json()["database"] == "connected"
    assert r.json()["restaurants"] >= 120
    assert "X-Request-ID" in h1.headers
    assert h1.headers.get("X-Content-Type-Options") == "nosniff"


def test_restaurant_and_menu_discovery(client: TestClient):
    res = client.get("/api/v1/restaurants?city=Bengaluru&is_open=true")
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    assert all(r["city"] == "Bengaluru" and r["is_open"] is True for r in data)

    r001 = client.get("/api/v1/restaurants/R001")
    assert r001.status_code == 200
    assert r001.json()["id"] == "R001"
    assert len(r001.json()["menu_items"]) == 25

    spicy_veg = client.get(
        "/api/v1/menu/search?city=Bengaluru&veg_type=veg&min_spice=3&max_price=300&exclude_allergens=peanut"
    )
    assert spicy_veg.status_code == 200
    items = spicy_veg.json()
    assert len(items) > 0
    for item in items:
        assert item["veg_type"] == "veg"
        assert item["spice_level"] >= 3
        assert item["price"] <= 300
        assert "peanut" not in item["allergens"]


def test_cart_coupon_idempotency_and_user_isolation(client: TestClient):
    auth_a = _register_and_login(client, "usera@twiggygenie.in")
    auth_b = _register_and_login(client, "userb@twiggygenie.in")
    headers_a = {"Authorization": f"Bearer {auth_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {auth_b['access_token']}"}

    client.delete("/api/v1/cart", headers=headers_a)

    add_res = client.post("/api/v1/cart/items", json={"menu_item_id": "D0001", "quantity": 2}, headers=headers_a)
    assert add_res.status_code == 200
    cart_a = add_res.json()
    assert len(cart_a["items"]) == 1
    assert cart_a["items"][0]["menu_item_id"] == "D0001"

    # Coupon validation
    cpn = client.post("/api/v1/cart/coupon/validate", json={"code": "SPICY20"}, headers=headers_a)
    assert cpn.status_code == 200
    assert cpn.json()["discount_amount"] > 0

    # User B isolation
    cart_b = client.get("/api/v1/cart", headers=headers_b).json()
    assert len(cart_b["items"]) == 0

    # Checkout
    chk = client.post("/api/v1/orders/checkout", json={"coupon_code": "SPICY20"}, headers=headers_a)
    assert chk.status_code == 200
    assert chk.json()["valid"] is True

    # Place order without confirmation must fail
    fail_order = client.post("/api/v1/orders", json={"confirmed": False}, headers=headers_a)
    assert fail_order.status_code == 400

    # Idempotent order creation
    idem = str(uuid.uuid4())
    ok1 = client.post(
        "/api/v1/orders",
        json={"confirmed": True, "coupon_code": "SPICY20", "idempotency_key": idem},
        headers=headers_a,
    )
    assert ok1.status_code == 201
    order_id = ok1.json()["id"]
    assert ok1.json()["status"] == "PENDING"

    ok2 = client.post(
        "/api/v1/orders",
        json={"confirmed": True, "coupon_code": "SPICY20", "idempotency_key": idem},
        headers=headers_a,
    )
    assert ok2.status_code == 201
    assert ok2.json()["id"] == order_id

    # User B cannot access User A's order
    forbidden = client.get(f"/api/v1/orders/{order_id}", headers=headers_b)
    assert forbidden.status_code == 404

    # Receipt & Cancel
    rcpt = client.get(f"/api/v1/orders/{order_id}/receipt", headers=headers_a)
    assert rcpt.status_code == 200
    cancel_res = client.post(f"/api/v1/orders/{order_id}/cancel", headers=headers_a)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"
