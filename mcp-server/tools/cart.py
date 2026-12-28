from typing import Any, Dict, Optional
from pydantic import Field
from services.commerce_client import CommerceAPIError, call_commerce_api


def register_cart_tools(mcp):
    @mcp.tool(description="Retrieve the authenticated user's current shopping cart and pricing breakdown.")
    async def get_cart() -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", "/api/v1/cart")
            return {"ok": True, "cart": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Add a menu item (e.g. D0001) to the authenticated user's cart.")
    async def add_to_cart(
        menu_item_id: str = Field(..., min_length=1, description="Menu item ID, e.g. D0001"),
        quantity: int = Field(1, ge=1, le=50, description="Quantity to add"),
        customizations: str = Field("", max_length=500, description="Optional preparation notes"),
        replace_cart: bool = Field(False, description="Set true to replace cart if items are from another restaurant"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api(
                "POST",
                "/api/v1/cart/items",
                params={"replace_cart": replace_cart},
                json_body={
                    "menu_item_id": menu_item_id,
                    "quantity": quantity,
                    "customizations": customizations,
                },
            )
            return {"ok": True, "cart": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Update quantity or customizations of an existing item in the cart.")
    async def update_cart_item(
        cart_item_id: int = Field(..., ge=1, description="Cart item ID"),
        quantity: Optional[int] = Field(None, ge=0, le=50, description="New quantity (0 removes the item)"),
        customizations: Optional[str] = Field(None, max_length=500, description="Updated customizations"),
    ) -> Dict[str, Any]:
        try:
            body: Dict[str, Any] = {}
            if quantity is not None:
                body["quantity"] = quantity
            if customizations is not None:
                body["customizations"] = customizations
            data = await call_commerce_api("PATCH", f"/api/v1/cart/items/{cart_item_id}", json_body=body)
            return {"ok": True, "cart": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Remove an item from the authenticated user's cart.")
    async def remove_from_cart(
        cart_item_id: int = Field(..., ge=1, description="Cart item ID to remove"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api("DELETE", f"/api/v1/cart/items/{cart_item_id}")
            return {"ok": True, "cart": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Clear all items from the authenticated user's cart.")
    async def clear_cart() -> Dict[str, Any]:
        try:
            data = await call_commerce_api("DELETE", "/api/v1/cart")
            return {"ok": True, "cart": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(description="Calculate item subtotal, taxes, delivery charges, discounts, and final payable amount.")
    async def calculate_cart_total() -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", "/api/v1/cart/calculate")
            return {"ok": True, "pricing": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}
