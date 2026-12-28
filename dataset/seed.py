"""Dataset ingestion and database seeding pipeline for Twiggy Genie.

Reads restaurants.json/csv and dishes.json/csv, preserves original IDs (R001..R120,
D0001..D3000), normalizes categories and allergens, handles missing values safely,
and seeds a demo user for immediate testing.
"""
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

# Allow running standalone from repo root or dataset/
ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models import (
    Address,
    Coupon,
    MenuCategory,
    MenuItem,
    MenuItemAllergen,
    MenuItemIngredient,
    Restaurant,
    User,
    UserPreference,
)

CUISINE_IMAGES = {
    "South Indian": "https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=800&q=80",
    "North Indian": "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=800&q=80",
    "Biryani": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=800&q=80",
    "Chinese": "https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=800&q=80",
    "Street Food": "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=800&q=80",
    "Desserts": "https://images.unsplash.com/photo-1551024601-bec78aea704b?auto=format&fit=crop&w=800&q=80",
    "Healthy": "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=800&q=80",
    "Seafood": "https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=800&q=80",
}

DEFAULT_EXTRACTED_DIR = Path(__file__).resolve().parent / "extracted" / "twiggy_genie_v1"


def _load_records(json_path: Path, csv_path: Path, is_dish: bool = False) -> List[Dict[str, Any]]:
    if json_path.exists():
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    if csv_path.exists():
        rows: List[Dict[str, Any]] = []
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if is_dish:
                    raw_allergens = row.get("allergens", "")
                    row["allergens"] = [a.strip() for a in raw_allergens.split(";") if a.strip()] if raw_allergens else []
                    row["jain_friendly"] = str(row.get("jain_friendly", "")).lower() in ("true", "1", "yes")
                    row["spice_level"] = int(row.get("spice_level") or 1)
                    row["price"] = float(row.get("price") or 0)
                    row["prep_minutes"] = int(row.get("prep_minutes") or 15)
                    row["rating"] = float(row.get("rating") or 0.0)
                else:
                    row["lat"] = float(row.get("lat") or 12.9716)
                    row["lng"] = float(row.get("lng") or 77.5946)
                    row["rating"] = float(row.get("rating") or 0.0)
                    row["is_open"] = str(row.get("is_open", "true")).lower() in ("true", "1", "yes")
                    row["price_band"] = int(row.get("price_band") or 2)
                rows.append(row)
        return rows
    raise FileNotFoundError(f"Neither {json_path} nor {csv_path} found.")


def ingest_dataset(
    db: Session,
    restaurants_data: List[Dict[str, Any]],
    dishes_data: List[Dict[str, Any]],
    reset_existing: bool = False,
) -> Dict[str, int]:
    if reset_existing:
        db.query(MenuItemAllergen).delete()
        db.query(MenuItemIngredient).delete()
        db.query(MenuItem).delete()
        db.query(MenuCategory).delete()
        db.query(Restaurant).delete()
        db.commit()

    existing_rest_ids = {r[0] for r in db.query(Restaurant.id).all()}
    existing_dish_ids = {d[0] for d in db.query(MenuItem.id).all()}

    cat_map: Dict[tuple[str, str], MenuCategory] = {
        (c.restaurant_id, c.name): c for c in db.query(MenuCategory).all()
    }

    rest_added = 0
    rest_cuisine_map: Dict[str, str] = {}
    for r in restaurants_data:
        rid = str(r["id"]).strip()
        cuisine = str(r.get("cuisine") or "Multi-Cuisine").strip()
        rest_cuisine_map[rid] = cuisine
        if rid in existing_rest_ids:
            continue
        rest = Restaurant(
            id=rid,
            name=str(r.get("name") or f"Restaurant {rid}").strip(),
            city=str(r.get("city") or "Bengaluru").strip(),
            cuisine=cuisine,
            description=str(r.get("description") or "").strip(),
            lat=float(r.get("lat") if r.get("lat") is not None else 12.9716),
            lng=float(r.get("lng") if r.get("lng") is not None else 77.5946),
            rating=float(r.get("rating") if r.get("rating") is not None else 4.0),
            open_hours=str(r.get("open_hours") or "10:00-23:00").strip(),
            is_open=bool(r.get("is_open", True)),
            price_band=int(r.get("price_band") if r.get("price_band") is not None else 2),
            image_url=r.get("image_url") or CUISINE_IMAGES.get(cuisine, CUISINE_IMAGES["North Indian"]),
        )
        db.add(rest)
        existing_rest_ids.add(rid)
        rest_added += 1

        # Create default menu category for each restaurant
        cat_name = f"{cuisine} Specials"
        if (rid, cat_name) not in cat_map:
            cat = MenuCategory(restaurant_id=rid, name=cat_name, display_order=1)
            db.add(cat)
            db.flush()
            cat_map[(rid, cat_name)] = cat

    db.commit()

    dish_added = 0
    for d in dishes_data:
        did = str(d["id"]).strip()
        rid = str(d["restaurant_id"]).strip()
        if did in existing_dish_ids or rid not in existing_rest_ids:
            continue

        cuisine = rest_cuisine_map.get(rid, "Specials")
        cat = cat_map.get((rid, f"{cuisine} Specials"))
        raw_allergens = d.get("allergens")
        ingredients_known = raw_allergens is not None
        allergens_list = [str(a).strip().lower() for a in (raw_allergens or []) if str(a).strip()]

        veg_type = str(d.get("veg_type") or "veg").strip().lower()
        if veg_type not in ("veg", "egg", "nonveg"):
            veg_type = "veg"

        spice = int(d.get("spice_level") if d.get("spice_level") is not None else 1)
        spice = max(0, min(5, spice))

        item = MenuItem(
            id=did,
            restaurant_id=rid,
            category_id=cat.id if cat else None,
            name=str(d.get("name") or f"Dish {did}").strip(),
            description=str(d.get("description") or f"Prepared fresh at {cuisine} kitchen.").strip(),
            veg_type=veg_type,
            jain_friendly=bool(d.get("jain_friendly", False)),
            spice_level=spice,
            price=float(d.get("price") if d.get("price") is not None else 199.0),
            prep_minutes=int(d.get("prep_minutes") if d.get("prep_minutes") is not None else 15),
            rating=float(d.get("rating") if d.get("rating") is not None else 4.0),
            is_available=bool(d.get("is_available", True)),
            ingredients_known=ingredients_known,
            image_url=d.get("image_url") or CUISINE_IMAGES.get(cuisine, CUISINE_IMAGES["North Indian"]),
        )
        db.add(item)
        existing_dish_ids.add(did)

        for allergen in allergens_list:
            db.add(MenuItemAllergen(menu_item_id=did, allergen_name=allergen))

        for ing in d.get("ingredients") or []:
            if str(ing).strip():
                db.add(MenuItemIngredient(menu_item_id=did, ingredient_name=str(ing).strip().lower()))

        dish_added += 1

    db.commit()
    return {"restaurants_added": rest_added, "dishes_added": dish_added}


def seed_demo_user(db: Session) -> None:
    demo = db.query(User).filter(User.email == "demo@twiggygenie.in").first()
    if demo:
        return
    demo = User(
        email="demo@twiggygenie.in",
        full_name="Aarav Sharma",
        phone="+91-9876543210",
        password_hash=get_password_hash("Demo@1234"),
        role="customer",
        is_active=True,
    )
    db.add(demo)
    db.flush()

    db.add(
        UserPreference(
            user_id=demo.id,
            diet_type="veg",
            allergies=["peanut"],
            preferred_cuisines=["South Indian", "North Indian"],
            default_city="Bengaluru",
            max_budget=400,
            spice_preference=3,
        )
    )
    db.add(
        Address(
            user_id=demo.id,
            label="Home",
            address_line="42, 100 Feet Road, Indiranagar",
            city="Bengaluru",
            pincode="560038",
            lat=12.9784,
            lng=77.6408,
            is_default=True,
        )
    )

    if not db.query(User).filter(User.email == "admin@twiggygenie.in").first():
        admin_user = User(
            email="admin@twiggygenie.in",
            full_name="Platform Admin",
            phone="+91-9800000000",
            password_hash=get_password_hash("Admin@1234"),
            role="platform_admin",
            is_active=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(UserPreference(user_id=admin_user.id, diet_type="veg", default_city="Bengaluru"))

    if not db.query(Coupon).filter(Coupon.code == "GENIE50").first():
        db.add(
            Coupon(
                code="GENIE50",
                description="Flat ₹50 off on orders ₹200+",
                discount_type="flat",
                discount_value=50.0,
                min_order_amount=200.0,
                one_time_per_user=True,
                is_active=True,
                expires_at=datetime.now(timezone.utc) + timedelta(days=365),
            )
        )
    if not db.query(Coupon).filter(Coupon.code == "SPICY20").first():
        db.add(
            Coupon(
                code="SPICY20",
                description="20% off up to ₹100 on orders ₹250+",
                discount_type="percent",
                discount_value=20.0,
                min_order_amount=250.0,
                max_discount=100.0,
                one_time_per_user=False,
                is_active=True,
                expires_at=datetime.now(timezone.utc) + timedelta(days=365),
            )
        )
    db.commit()


def run_seed(data_dir: Path = DEFAULT_EXTRACTED_DIR) -> Dict[str, int]:
    Base.metadata.create_all(bind=engine)
    rests = _load_records(data_dir / "restaurants.json", data_dir / "restaurants.csv", is_dish=False)
    dishes = _load_records(data_dir / "dishes.json", data_dir / "dishes.csv", is_dish=True)
    db = SessionLocal()
    try:
        stats = ingest_dataset(db, rests, dishes)
        seed_demo_user(db)
        return stats
    finally:
        db.close()


if __name__ == "__main__":
    result = run_seed()
    print(f"Seed complete: {result}")
