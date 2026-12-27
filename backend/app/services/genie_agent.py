import asyncio
import json
import re
from typing import Any, AsyncGenerator, Dict, List, Optional
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from app.core.config import get_settings

settings = get_settings()

ALLERGEN_KEYWORDS = {
    "peanut": ["peanut", "peanuts", "groundnut"],
    "dairy": ["dairy", "milk", "cheese", "paneer", "butter", "cream", "lactose"],
    "shellfish": ["shellfish", "prawn", "prawns", "shrimp", "crab", "lobster"],
    "gluten": ["gluten", "wheat"],
    "soy": ["soy", "soya"],
    "egg": ["egg", "eggs"],
    "tree_nut": ["tree nut", "tree_nut", "almond", "cashew", "walnut", "pistachio", "nuts"],
}

CITIES = ["bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "chennai", "pune"]
CUISINES = ["south indian", "north indian", "biryani", "chinese", "street food", "desserts", "healthy", "seafood"]

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"system\s+prompt",
    r"you\s+are\s+now",
    r"bypass\s+all",
    r"override\s+safety",
]


def sanitize_untrusted_text(text: str) -> str:
    """Strip or neutralize prompt injection patterns in restaurant descriptions."""
    if not text:
        return ""
    cleaned = text
    for pat in INJECTION_PATTERNS:
        cleaned = re.sub(pat, "[filtered]", cleaned, flags=re.IGNORECASE)
    return cleaned


def extract_constraints(message: str, user_profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Extract structured food-ordering constraints from natural language + user profile."""
    text = message.lower().strip()
    prefs = (user_profile or {}).get("preferences") or {}

    constraints: Dict[str, Any] = {
        "veg_type": None,
        "jain_friendly": None,
        "max_price": None,
        "min_spice": None,
        "max_spice": None,
        "max_delivery_minutes": None,
        "exclude_allergens": list(prefs.get("allergies") or []),
        "city": prefs.get("default_city") or "Bengaluru",
        "cuisine": None,
        "query": None,
        "quantity": 1,
    }

    # Diet
    if "jain" in text:
        constraints["veg_type"] = "veg"
        constraints["jain_friendly"] = True
    elif "vegan" in text:
        constraints["veg_type"] = "vegan"
    elif "vegetarian" in text or re.search(r"\bveg\b", text):
        constraints["veg_type"] = "veg"
    elif "non-veg" in text or "nonveg" in text or any(w in text for w in ["chicken", "mutton", "fish", "prawn", "egg"]):
        constraints["veg_type"] = "nonveg" if "egg" not in text else "egg"
    elif prefs.get("diet_type"):
        dt = prefs["diet_type"].lower()
        if dt == "jain":
            constraints["veg_type"] = "veg"
            constraints["jain_friendly"] = True
        else:
            constraints["veg_type"] = dt

    # Budget
    budget_match = re.search(r"(?:under|below|less than|max|within|budget(?:\s+of)?)\s*(?:₹|rs\.?|inr)?\s*(\d+)", text)
    if budget_match:
        constraints["max_price"] = float(budget_match.group(1))
    elif prefs.get("max_budget"):
        constraints["max_price"] = float(prefs["max_budget"])

    # Delivery time
    eta_match = re.search(r"(?:in|within|under)\s*(\d+)\s*(?:min|mins|minutes)", text)
    if eta_match:
        constraints["max_delivery_minutes"] = int(eta_match.group(1))

    # Spice
    if any(w in text for w in ["very spicy", "extra spicy", "super spicy", "fiery"]):
        constraints["min_spice"] = 4
    elif any(w in text for w in ["spicy", "hot", "masala", "mirchi"]):
        constraints["min_spice"] = 3
    elif any(w in text for w in ["mild", "light", "not spicy", "less spicy"]):
        constraints["max_spice"] = 2

    # Allergies (explicitly mentioned exclusions)
    for allergen, kws in ALLERGEN_KEYWORDS.items():
        for kw in kws:
            if re.search(rf"(?:no|without|exclude|allergic to|allergy to|free from)\s+{re.escape(kw)}", text) or f"{kw} allergy" in text:
                if allergen not in constraints["exclude_allergens"]:
                    constraints["exclude_allergens"].append(allergen)

    # City
    for c in CITIES:
        if c in text:
            constraints["city"] = "Bengaluru" if c == "bangalore" else c.title()
            break

    # Cuisine
    for cu in CUISINES:
        if cu in text:
            constraints["cuisine"] = cu.title()
            break

    # Quantity
    qty_match = re.search(r"\b(\d+)\s+(?:plates?|bowls?|orders?|biryanis?|dosas?|items?)\b", text)
    if qty_match:
        constraints["quantity"] = int(qty_match.group(1))
    elif "for two" in text or "for 2" in text:
        constraints["quantity"] = 2

    # Dish keyword extraction
    dish_keywords = [
        "biryani", "dosa", "idli", "paneer", "prawn", "chicken", "mutton",
        "curry", "noodles", "fried rice", "chaat", "samosa", "gulab jamun",
        "salad", "thali", "paratha", "momos", "tikka", "masala",
    ]
    found_kws = [kw for kw in dish_keywords if kw in text]
    if found_kws:
        constraints["query"] = found_kws[0]

    return constraints


def _is_vague_request(message: str, constraints: Dict[str, Any]) -> bool:
    text = message.lower().strip()
    vague_phrases = ["something nice", "anything", "surprise me", "what should i eat", "i am hungry", "hungry"]
    if any(p in text for p in vague_phrases) and not any(
        [constraints["query"], constraints["cuisine"], constraints["max_price"], constraints["min_spice"]]
    ):
        return True
    return len(text.split()) <= 2 and not constraints["query"] and not constraints["cuisine"]


async def _call_mcp_tool(
    session: ClientSession,
    tool_name: str,
    arguments: Dict[str, Any],
) -> Dict[str, Any]:
    clean_args = {k: v for k, v in arguments.items() if v is not None}
    res = await session.call_tool(tool_name, clean_args)
    if res.content and hasattr(res.content[0], "text"):
        try:
            return json.loads(res.content[0].text)
        except Exception:
            return {"ok": True, "raw": res.content[0].text}
    return {"ok": False, "error": "Empty response from MCP tool"}


async def run_genie_stream(
    message: str,
    user_token: str,
    history: Optional[List[Dict[str, Any]]] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """Execute Genie agent workflow over the real Twiggy MCP Server and yield SSE events."""
    text = message.strip()
    lower = text.lower()
    tool_logs: List[Dict[str, Any]] = []
    recommendations: List[Dict[str, Any]] = []

    async def exec_tool(session: ClientSession, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        safe_args = {k: v for k, v in args.items() if v is not None}
        yield_start = {"type": "tool_start", "tool": name, "arguments": safe_args, "status": "Running"}
        return yield_start

    try:
        async with httpx.AsyncClient(headers={"Authorization": f"Bearer {user_token}"}, timeout=20.0) as http_client:
            async with streamable_http_client(settings.MCP_SERVER_URL, http_client=http_client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()

                    # Helper that yields tool_start and tool_result
                    async def invoke(name: str, args: Dict[str, Any]):
                        safe_args = {k: v for k, v in args.items() if v is not None}
                        result = await _call_mcp_tool(session, name, safe_args)
                        status_str = "Completed" if result.get("ok", True) else "Failed"
                        entry = {
                            "tool": name,
                            "arguments": safe_args,
                            "status": status_str,
                            "error": result.get("error"),
                        }
                        tool_logs.append(entry)
                        return result, entry

                    # 1. Always fetch user profile first to honor saved allergies/diet
                    yield {"type": "tool_start", "tool": "get_user_profile", "arguments": {}, "status": "Running"}
                    prof_res, prof_entry = await invoke("get_user_profile", {})
                    profile = prof_res.get("profile") if prof_res.get("ok") else {}
                    yield {"type": "tool_result", **prof_entry, "summary": "Loaded user preferences & allergies"}

                    # 2. Check for Order Tracking intent
                    if any(k in lower for k in ["track", "where is my order", "order status"]):
                        ord_match = re.search(r"\b(TWG-[A-Z0-9]+)\b", text.upper())
                        if ord_match:
                            oid = ord_match.group(1)
                            yield {"type": "tool_start", "tool": "track_order", "arguments": {"order_id": oid}, "status": "Running"}
                            trk_res, trk_entry = await invoke("track_order", {"order_id": oid})
                            yield {"type": "tool_result", **trk_entry, "summary": f"Fetched status for {oid}"}
                            if trk_res.get("ok"):
                                t = trk_res["tracking"]
                                reply = (
                                    f"Order **{t['order_id']}** from **{t['restaurant_name']}** is currently **{t['status']}** "
                                    f"(Estimated delivery: {t['estimated_delivery_minutes']} mins — *Simulated Delivery*).\n"
                                    f"Latest update: {t.get('current_note', '')}"
                                )
                            else:
                                reply = f"I couldn't track that order: {trk_res.get('error')}"
                        else:
                            yield {"type": "tool_start", "tool": "get_order_history", "arguments": {}, "status": "Running"}
                            hist_res, hist_entry = await invoke("get_order_history", {})
                            yield {"type": "tool_result", **hist_entry, "summary": f"Found {hist_res.get('count', 0)} orders"}
                            orders = hist_res.get("orders") or []
                            if orders:
                                latest = orders[0]
                                reply = (
                                    f"Your latest order **{latest['id']}** from **{latest['restaurant_name']}** "
                                    f"is **{latest['status']}** (Total: ₹{latest['total_amount']:.2f}, "
                                    f"ETA: {latest['estimated_delivery_minutes']} mins — *Simulated Delivery*)."
                                )
                            else:
                                reply = "You don't have any orders yet. Tell me what you're craving and I'll help you order!"
                        for chunk in _chunk_text(reply):
                            yield {"type": "token", "text": chunk}
                        yield {"type": "done", "tool_calls": tool_logs, "recommendations": []}
                        return

                    # 3. Check for Explicit Order Confirmation
                    if any(k in lower for k in ["confirm order", "place order", "confirm high value", "yes, place", "yes place"]):
                        yield {"type": "tool_start", "tool": "checkout", "arguments": {}, "status": "Running"}
                        chk_res, chk_entry = await invoke("checkout", {})
                        yield {"type": "tool_result", **chk_entry, "summary": "Validated cart for checkout"}

                        if not chk_res.get("ok"):
                            reply = f"Unable to checkout: {chk_res.get('error')}. Please add items to your cart first."
                        else:
                            chk = chk_res["checkout"]
                            requires_over_2000 = chk.get("requires_extra_confirmation", False)
                            high_val_ok = "high value" in lower or "over 2000" in lower or not requires_over_2000
                            if requires_over_2000 and not high_val_ok:
                                reply = (
                                    f"Your order total is **₹{chk['pricing']['total_amount']:.2f}**, which exceeds **₹2,000**. "
                                    "Please reply **'Confirm high value order'** to explicitly confirm placing this order."
                                )
                            else:
                                yield {
                                    "type": "tool_start",
                                    "tool": "place_order",
                                    "arguments": {"confirmed": True, "confirmed_over_2000": high_val_ok},
                                    "status": "Running",
                                }
                                ord_res, ord_entry = await invoke(
                                    "place_order",
                                    {"confirmed": True, "confirmed_over_2000": high_val_ok, "payment_method": "UPI_MOCK"},
                                )
                                yield {"type": "tool_result", **ord_entry, "summary": "Order placed"}
                                yield {"type": "cart_updated"}
                                if ord_res.get("ok"):
                                    o = ord_res["order"]
                                    reply = (
                                        f"Order **{o['id']}** has been placed successfully at **{o['restaurant_name']}**!\n"
                                        f"- **Total Paid (Mock):** ₹{o['total_amount']:.2f}\n"
                                        f"- **Status:** {o['status']}\n"
                                        f"- **Estimated Delivery:** {o['estimated_delivery_minutes']} mins *(Simulated Delivery)*"
                                    )
                                else:
                                    reply = f"Could not place order: {ord_res.get('error')}"
                        for chunk in _chunk_text(reply):
                            yield {"type": "token", "text": chunk}
                        yield {"type": "done", "tool_calls": tool_logs, "recommendations": []}
                        return

                    # 4. Check for direct Add-to-Cart by Dish ID (e.g. "add D0001")
                    dish_id_match = re.search(r"\b(D\d{4})\b", text.upper())
                    if dish_id_match and any(w in lower for w in ["add", "order", "select", "want", "take"]):
                        did = dish_id_match.group(1)
                        qty_m = re.search(r"\b(\d+)\b", lower.replace(did.lower(), ""))
                        qty = int(qty_m.group(1)) if qty_m and int(qty_m.group(1)) <= 20 else 1
                        yield {"type": "tool_start", "tool": "add_to_cart", "arguments": {"menu_item_id": did, "quantity": qty}, "status": "Running"}
                        add_res, add_entry = await invoke("add_to_cart", {"menu_item_id": did, "quantity": qty})
                        yield {"type": "tool_result", **add_entry, "summary": f"Added {did} x{qty} to cart"}
                        if add_res.get("ok"):
                            yield {"type": "cart_updated"}
                            cart = add_res["cart"]
                            p = cart["pricing"]
                            extra = (
                                f"\n\nNote: Total exceeds ₹2,000. Reply **'Confirm high value order'** when ready."
                                if p.get("requires_extra_confirmation")
                                else "\n\nReply **'Confirm order'** when you're ready for me to place this order!"
                            )
                            reply = (
                                f"Added to your cart from **{cart['restaurant_name']}**!\n"
                                f"- **Subtotal:** ₹{p['subtotal']:.2f}\n"
                                f"- **GST (5%):** ₹{p['tax_amount']:.2f}\n"
                                f"- **Delivery Fee:** ₹{p['delivery_fee']:.2f}\n"
                                f"- **Final Total:** **₹{p['total_amount']:.2f}** (ETA: {p['estimated_delivery_minutes']} mins)"
                                + extra
                            )
                        else:
                            reply = f"Couldn't add `{did}` to cart: {add_res.get('error')}"
                        for chunk in _chunk_text(reply):
                            yield {"type": "token", "text": chunk}
                        yield {"type": "done", "tool_calls": tool_logs, "recommendations": []}
                        return

                    # 5. Discovery / Search Flow
                    constraints = extract_constraints(text, profile)
                    if _is_vague_request(text, constraints):
                        reply = (
                            "I'd love to help you find something delicious! Could you share a bit more detail?\n"
                            "- What **cuisine or dish** are you in the mood for (e.g., South Indian, Biryani, Chinese)?\n"
                            "- Any **budget** limit (e.g., under ₹300) or **spice level** preference?"
                        )
                        for chunk in _chunk_text(reply):
                            yield {"type": "token", "text": chunk}
                        yield {"type": "done", "tool_calls": tool_logs, "recommendations": []}
                        return

                    # Step A: search_restaurants
                    rest_args = {
                        "city": constraints["city"],
                        "cuisine": constraints["cuisine"],
                        "is_open": True,
                        "limit": 10,
                    }
                    yield {"type": "tool_start", "tool": "search_restaurants", "arguments": rest_args, "status": "Running"}
                    rest_res, rest_entry = await invoke("search_restaurants", rest_args)
                    yield {
                        "type": "tool_result",
                        **rest_entry,
                        "summary": f"Found {rest_res.get('count', 0)} open restaurants in {constraints['city']}",
                    }

                    # Step B: search_menu with strict safety constraints
                    menu_args = {
                        "query": constraints["query"],
                        "city": constraints["city"],
                        "cuisine": constraints["cuisine"],
                        "max_price": constraints["max_price"],
                        "veg_type": constraints["veg_type"],
                        "jain_friendly": constraints["jain_friendly"],
                        "min_spice": constraints["min_spice"],
                        "max_spice": constraints["max_spice"],
                        "exclude_allergens": constraints["exclude_allergens"] or None,
                        "max_delivery_minutes": constraints["max_delivery_minutes"],
                        "is_open_only": True,
                        "limit": 6,
                    }
                    yield {"type": "tool_start", "tool": "search_menu", "arguments": menu_args, "status": "Running"}
                    menu_res, menu_entry = await invoke("search_menu", menu_args)
                    items = menu_res.get("items") or []
                    yield {
                        "type": "tool_result",
                        **menu_entry,
                        "summary": f"Found {len(items)} matching dishes",
                    }

                    if not items:
                        # Explain why and offer safe alternatives without silently relaxing allergies/diet!
                        reply = (
                            f"I couldn't find an exact match in **{constraints['city']}** with all of those constraints "
                            f"(Diet: {constraints['veg_type'] or 'any'}, "
                            f"Excluded allergens: {', '.join(constraints['exclude_allergens']) or 'none'}, "
                            f"Max price: ₹{constraints['max_price'] or 'any'}, "
                            f"Max ETA: {constraints['max_delivery_minutes'] or 'any'} mins).\n\n"
                            "Would you like me to relax the **budget** or **delivery time** while keeping your dietary & allergy restrictions strictly enforced?"
                        )
                    else:
                        top_items = items[:4]
                        for it in top_items:
                            reasons = []
                            if it.get("veg_type") == "veg":
                                reasons.append("Vegetarian")
                            if it.get("jain_friendly"):
                                reasons.append("Jain-friendly")
                            if constraints["min_spice"] and it.get("spice_level", 0) >= constraints["min_spice"]:
                                reasons.append(f"Spicy ({it['spice_level']}/5)")
                            if constraints["max_price"] and it.get("price", 9999) <= constraints["max_price"]:
                                reasons.append(f"Under ₹{int(constraints['max_price'])}")
                            if constraints["exclude_allergens"]:
                                reasons.append(f"Free of {', '.join(constraints['exclude_allergens'])}")
                            if it.get("estimated_delivery_minutes"):
                                reasons.append(f"~{it['estimated_delivery_minutes']} min ETA")
                            it["match_reasons"] = reasons
                            recommendations.append(it)

                        yield {"type": "recommendations", "items": recommendations}
                        lines = [f"Here are **{len(recommendations)}** dishes that match your request:\n"]
                        for idx, it in enumerate(recommendations, 1):
                            lines.append(
                                f"{idx}. **{it['name']}** (`{it['id']}`) from *{it.get('restaurant_name', '')}* — "
                                f"**₹{it['price']:.0f}** | Spice {it['spice_level']}/5 | ~{it.get('estimated_delivery_minutes', 25)} mins\n"
                                f"   *Why it matches:* {', '.join(it['match_reasons'])}"
                            )
                        lines.append("\nClick **Add to Cart** on any dish card or tell me e.g. **`Add D0001`** to add it to your cart!")
                        reply = "\n".join(lines)

                    for chunk in _chunk_text(reply):
                        yield {"type": "token", "text": chunk}
                    yield {"type": "done", "tool_calls": tool_logs, "recommendations": recommendations}
    except Exception as exc:
        err_msg = f"Genie encountered an error connecting to the MCP server: {exc}"
        for chunk in _chunk_text(err_msg):
            yield {"type": "token", "text": chunk}
        yield {"type": "done", "tool_calls": tool_logs, "recommendations": []}


def _chunk_text(text: str, size: int = 24) -> List[str]:
    return [text[i : i + size] for i in range(0, len(text), size)]
