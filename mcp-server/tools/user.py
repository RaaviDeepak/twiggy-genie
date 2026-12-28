from typing import Any, Dict, List, Optional
from pydantic import Field
from services.commerce_client import CommerceAPIError, call_commerce_api


def register_user_tools(mcp):
    @mcp.tool(description="Retrieve the authenticated user's profile, saved addresses, and dietary preferences.")
    async def get_user_profile() -> Dict[str, Any]:
        try:
            data = await call_commerce_api("GET", "/api/v1/users/profile")
            return {"ok": True, "profile": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}

    @mcp.tool(
        description="Update the authenticated user's dietary preferences, allergies, preferred cuisines, city, or budget."
    )
    async def update_user_preferences(
        diet_type: Optional[str] = Field(None, description="veg, vegan, jain, egg, or nonveg"),
        allergies: Optional[List[str]] = Field(None, description="List of allergies, e.g. ['peanut', 'dairy']"),
        preferred_cuisines: Optional[List[str]] = Field(None, description="Preferred cuisines"),
        default_city: Optional[str] = Field(None, description="Default delivery city"),
        max_budget: Optional[float] = Field(None, ge=0, description="Default max budget in INR"),
        spice_preference: Optional[int] = Field(None, ge=0, le=5, description="Preferred spice level (0-5)"),
    ) -> Dict[str, Any]:
        try:
            body: Dict[str, Any] = {}
            if diet_type is not None:
                body["diet_type"] = diet_type
            if allergies is not None:
                body["allergies"] = allergies
            if preferred_cuisines is not None:
                body["preferred_cuisines"] = preferred_cuisines
            if default_city is not None:
                body["default_city"] = default_city
            if max_budget is not None:
                body["max_budget"] = max_budget
            if spice_preference is not None:
                body["spice_preference"] = spice_preference
            data = await call_commerce_api("PUT", "/api/v1/users/preferences", json_body=body)
            return {"ok": True, "preferences": data}
        except (PermissionError, CommerceAPIError) as exc:
            return {"ok": False, "error": str(exc)}
