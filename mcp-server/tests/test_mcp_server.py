import json
import os
import subprocess
import sys
import time
from pathlib import Path
import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PYTHON_EXE = sys.executable


def _wait_for_health(url: str, timeout: float = 15.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=1.5)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.3)
    raise RuntimeError(f"Service at {url} did not become healthy in time")


@pytest.fixture(scope="module")
def live_services():
    env = os.environ.copy()
    env["BACKEND_URL"] = "http://127.0.0.1:8010"
    env["ORDER_SIM_ENABLED"] = "false"

    backend_proc = subprocess.Popen(
        [PYTHON_EXE, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8010"],
        cwd=str(ROOT_DIR / "backend"),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    mcp_env = env.copy()
    mcp_env["MCP_PORT"] = "8011"
    mcp_proc = subprocess.Popen(
        [PYTHON_EXE, "server.py"],
        cwd=str(ROOT_DIR / "mcp-server"),
        env=mcp_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        _wait_for_health("http://127.0.0.1:8010/health")
        _wait_for_health("http://127.0.0.1:8011/health")
        yield {"backend": "http://127.0.0.1:8010", "mcp": "http://127.0.0.1:8011/mcp"}
    finally:
        mcp_proc.terminate()
        backend_proc.terminate()
        mcp_proc.wait(timeout=5)
        backend_proc.wait(timeout=5)


def _get_token(backend_url: str, email: str) -> str:
    r = httpx.post(
        f"{backend_url}/api/v1/auth/register",
        json={"email": email, "full_name": "MCP Tester", "password": "TestPass@123", "default_city": "Bengaluru"},
    )
    if r.status_code == 201:
        return r.json()["access_token"]
    r = httpx.post(f"{backend_url}/api/v1/auth/login", json={"email": email, "password": "TestPass@123"})
    r.raise_for_status()
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_mcp_tools_discovery_auth_and_flow(live_services):
    mcp_url = live_services["mcp"]
    backend_url = live_services["backend"]
    token_a = _get_token(backend_url, "mcpa@twiggygenie.in")
    token_b = _get_token(backend_url, "mcpb@twiggygenie.in")

    # 1. Unauthenticated tool call must be rejected cleanly
    async with streamable_http_client(mcp_url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_res = await session.list_tools()
            tool_names = {t.name for t in tools_res.tools}
            expected = {
                "search_restaurants", "get_restaurant_details", "search_menu", "get_menu_item_details",
                "get_cart", "add_to_cart", "update_cart_item", "remove_from_cart", "clear_cart",
                "calculate_cart_total", "checkout", "place_order", "get_order_details",
                "get_order_history", "track_order", "cancel_order", "get_user_profile", "update_user_preferences",
            }
            assert expected.issubset(tool_names)

            unauth_call = await session.call_tool("get_cart", {})
            payload = json.loads(unauth_call.content[0].text)
            assert payload["ok"] is False
            assert "Authentication required" in payload["error"]

    # 2. Authenticated end-to-end flow via Streamable HTTP
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token_a}"}) as http_client:
        async with streamable_http_client(mcp_url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # Clear cart first
                await session.call_tool("clear_cart", {})

                # Search menu for spicy veg under 300, no peanuts
                search_res = await session.call_tool(
                    "search_menu",
                    {
                        "city": "Bengaluru",
                        "veg_type": "veg",
                        "min_spice": 3,
                        "max_price": 300,
                        "exclude_allergens": ["peanut"],
                        "max_delivery_minutes": 30,
                    },
                )
                search_data = json.loads(search_res.content[0].text)
                assert search_data["ok"] is True
                assert search_data["count"] > 0
                chosen_id = search_data["items"][0]["id"]

                # Add to cart
                add_res = await session.call_tool("add_to_cart", {"menu_item_id": chosen_id, "quantity": 1})
                add_data = json.loads(add_res.content[0].text)
                assert add_data["ok"] is True
                assert len(add_data["cart"]["items"]) == 1

                # Checkout
                chk_res = await session.call_tool("checkout", {})
                chk_data = json.loads(chk_res.content[0].text)
                assert chk_data["ok"] is True
                assert chk_data["checkout"]["valid"] is True

                # Place order with confirmation
                ord_res = await session.call_tool("place_order", {"confirmed": True, "payment_method": "UPI_MOCK"})
                ord_data = json.loads(ord_res.content[0].text)
                assert ord_data["ok"] is True
                order_id = ord_data["order"]["id"]

                # Track order
                trk_res = await session.call_tool("track_order", {"order_id": order_id})
                trk_data = json.loads(trk_res.content[0].text)
                assert trk_data["ok"] is True
                assert trk_data["tracking"]["order_id"] == order_id

    # 3. User B isolation over MCP
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token_b}"}) as http_client_b:
        async with streamable_http_client(mcp_url, http_client=http_client_b) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                other_ord = await session.call_tool("get_order_details", {"order_id": order_id})
                other_data = json.loads(other_ord.content[0].text)
                assert other_data["ok"] is False
