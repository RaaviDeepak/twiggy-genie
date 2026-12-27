import math
from typing import Optional, Tuple

CITY_CENTERS = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_city_coords(city: Optional[str]) -> Tuple[float, float]:
    if not city:
        return CITY_CENTERS["bengaluru"]
    return CITY_CENTERS.get(city.strip().lower(), CITY_CENTERS["bengaluru"])


def calculate_delivery_eta_minutes(
    prep_minutes: int,
    rest_lat: float,
    rest_lng: float,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
    city: Optional[str] = None,
) -> int:
    if user_lat is None or user_lng is None:
        user_lat, user_lng = get_city_coords(city)
    dist_km = haversine_km(rest_lat, rest_lng, user_lat, user_lng)
    # Realistic city travel estimate: ~2.2 min per km + 3 min pickup buffer, capped reasonably
    travel_minutes = max(5, min(35, round(dist_km * 2.2) + 3))
    return int(prep_minutes + travel_minutes)
