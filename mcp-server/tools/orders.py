from typing import Any, Dict, Optional
from pydantic import Field
from services.commerce_client import CommerceAPIError, call_commerce_api


def register_order_tools(mcp):
    @mcp.tool(description="Validate the cart, delivery address, and pricing to prepare for checkout.")
    async def checkout(
        address_id: Optional[int] = Field(None, description="Saved address ID"),
        delivery_address: Optional[str] = Field(None, description="Custom delivery address string"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api(
                "POST",
                "/api/v1/orders/checkout",
                json_body={"address_id": address_id, "delivery_address": delivery_address},
            )
            return {"ok": True, "checkout": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(
        description=(
            "Place an order from the current cart. MUST only be called after explicit user confirmation "
            "(confirmed=true). If total exceeds 2000 INR, confirmed_over_2000=true is also required."
        )
    )
    async def place_order(
        confirmed: bool = Field(..., description="Must be true after explicit user confirmation"),
        confirmed_over_2000: bool = Field(False, description="Must be true when order total exceeds 2000 INR"),
        address_id: Optional[int] = Field(None, description="Saved address ID"),
        delivery_address: Optional[str] = Field(None, description="Delivery address override"),
        payment_method: str = Field("UPI_MOCK", description="Mock payment method (UPI_MOCK, CARD_MOCK, COD_MOCK)"),
        notes: str = Field("", max_length=500, description="Delivery instructions"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api(
                "POST",
                "/api/v1/orders",
                json_body={
                    "confirmed": confirmed,
                    "confirmed_over_2000": confirmed_over_2000,
                    "address_id": address_id,
                    "delivery_address": delivery_address,
                    "payment_method": payment_method,
                    "notes": notes,
                },
            )
            return {"ok": True, "order": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Retrieve complete details for a specific order belonging to the authenticated user.")
    async def get_order_details(
        order_id: str = Field(..., min_length=1, description="Order ID, e.g. TWG-1234ABCD"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", f"/api/v1/orders/{order_id}")
            return {"ok": True, "order": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Retrieve the authenticated user's order history.")
    async def get_order_history() -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", "/api/v1/orders")
            return {"ok": True, "count": len(data), "orders": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Track live/simulated status and delivery estimate for an order.")
    async def track_order(
        order_id: str = Field(..., min_length=1, description="Order ID to track"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", f"/api/v1/orders/{order_id}/track")
            return {"ok": True, "tracking": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Cancel an eligible order (Pending, Confirmed, or Preparing) according to business rules.")
    async def cancel_order(
        order_id: str = Field(..., min_length=1, description="Order ID to cancel"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api("POST", f"/api/v1/orders/{order_id}/cancel")
            return {"ok": True, "order": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}
