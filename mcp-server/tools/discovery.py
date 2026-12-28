from typing import Any, Dict, List, Optional
from pydantic import Field
from services.commerce_client import CommerceAPIError, call_commerce_api


def register_discovery_tools(mcp):
    @mcp.tool(
        description="Search restaurants by city, cuisine, minimum rating, open status, price band, or keyword."
    )
    async def search_restaurants(
        city: Optional[str] = Field(None, description="City name, e.g. Bengaluru, Mumbai, Delhi"),
        cuisine: Optional[str] = Field(None, description="Cuisine type, e.g. South Indian, North Indian, Biryani"),
        min_rating: Optional[float] = Field(None, ge=0, le=5, description="Minimum rating from 0 to 5"),
        is_open: Optional[bool] = Field(True, description="Filter by open restaurants (default true)"),
        max_price_band: Optional[int] = Field(None, ge=1, le=4, description="Max price band 1 (budget) to 4 (premium)"),
        query: Optional[str] = Field(None, description="Search keyword for restaurant name or cuisine"),
        limit: int = Field(20, ge=1, le=50, description="Maximum results to return"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api(
                "GET",
                "/api/v1/restaurants",
                params={
                    "city": city,
                    "cuisine": cuisine,
                    "min_rating": min_rating,
                    "is_open": is_open,
                    "max_price_band": max_price_band,
                    "q": query,
                    "limit": limit,
                },
            )
            return {"ok": True, "count": len(data), "restaurants": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(
        description="Get full details and menu items for a specific restaurant by restaurant_id (e.g. R001)."
    )
    async def get_restaurant_details(
        restaurant_id: str = Field(..., min_length=1, description="Restaurant ID, e.g. R001"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", f"/api/v1/restaurants/{restaurant_id}")
            return {"ok": True, "restaurant": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(
        description=(
            "Search menu items across restaurants by keywords, max_price, cuisine, dietary preference "
            "(veg, vegan, egg, nonveg), jain_friendly, spice_level, excluded allergens, and max delivery time."
        )
    )
    async def search_menu(
        query: Optional[str] = Field(None, description="Dish keyword, e.g. dosa, biryani, paneer"),
        city: Optional[str] = Field(None, description="City name"),
        cuisine: Optional[str] = Field(None, description="Cuisine filter"),
        restaurant_id: Optional[str] = Field(None, description="Filter by specific restaurant ID"),
        max_price: Optional[float] = Field(None, ge=0, description="Maximum dish price in INR"),
        veg_type: Optional[str] = Field(None, description="Dietary type: veg, vegan, egg, or nonveg"),
        jain_friendly: Optional[bool] = Field(None, description="True for Jain-friendly dishes only"),
        min_spice: Optional[int] = Field(None, ge=0, le=5, description="Minimum spice level (0-5)"),
        max_spice: Optional[int] = Field(None, ge=0, le=5, description="Maximum spice level (0-5)"),
        exclude_allergens: Optional[List[str]] = Field(None, description="Allergens to strictly exclude, e.g. ['peanut', 'dairy']"),
        max_delivery_minutes: Optional[int] = Field(None, ge=1, description="Maximum estimated delivery time in minutes"),
        is_open_only: bool = Field(True, description="Only include items from currently open restaurants"),
        limit: int = Field(20, ge=1, le=50, description="Max number of dishes to return"),
    ) -> Dict[str, Any]:
        try:
            allergens_csv = ",".join(exclude_allergens) if exclude_allergens else None
            data = await call_commerce_api(
                "GET",
                "/api/v1/menu/search",
                params={
                    "q": query,
                    "city": city,
                    "cuisine": cuisine,
                    "restaurant_id": restaurant_id,
                    "max_price": max_price,
                    "veg_type": veg_type,
                    "jain_friendly": jain_friendly,
                    "min_spice": min_spice,
                    "max_spice": max_spice,
                    "exclude_allergens": allergens_csv,
                    "max_delivery_minutes": max_delivery_minutes,
                    "is_open_only": is_open_only,
                    "limit": limit,
                },
            )
            return {"ok": True, "count": len(data), "items": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(
        description="Get complete details for a specific menu item including price, allergens, ingredients_known flag, and delivery ETA."
    )
    async def get_menu_item_details(
        menu_item_id: str = Field(..., min_length=1, description="Menu item ID, e.g. D0001"),
    ) -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", f"/api/v1/menu/{menu_item_id}")
            return {"ok": True, "item": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}
