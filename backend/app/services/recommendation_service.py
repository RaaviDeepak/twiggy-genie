from typing import List
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from app.models import MenuItem, MenuItemAllergen, Order, OrderItem, Restaurant, User


def get_personalized_recommendations(db: Session, user: User, limit: int = 8) -> List[MenuItem]:
    prefs = user.preferences
    query = (
        db.query(MenuItem)
        .join(Restaurant, MenuItem.restaurant_id == Restaurant.id)
        .options(joinedload(MenuItem.restaurant), joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(Restaurant.is_open == True, MenuItem.is_available == True)
    )

    if prefs:
        if prefs.default_city:
            query = query.filter(func.lower(Restaurant.city) == prefs.default_city.lower())
        if prefs.diet_type == "jain":
            query = query.filter(MenuItem.jain_friendly == True, MenuItem.veg_type == "veg")
        elif prefs.diet_type in ("veg", "vegan"):
            query = query.filter(MenuItem.veg_type == "veg")

        allergies = [a.lower() for a in (prefs.allergies or [])]
        if prefs.diet_type == "vegan":
            allergies = list(set(allergies + ["dairy", "egg", "shellfish"]))
        if allergies:
            query = query.filter(MenuItem.ingredients_known == True)
            bad_ids = db.query(MenuItemAllergen.menu_item_id).filter(
                func.lower(MenuItemAllergen.allergen_name).in_(allergies)
            )
            query = query.filter(~MenuItem.id.in_(bad_ids))
        if prefs.max_budget:
            query = query.filter(MenuItem.price <= float(prefs.max_budget))

    return query.order_by(MenuItem.rating.desc(), MenuItem.id.asc()).limit(limit).all()


def get_popular_dishes(db: Session, city: str | None = None, limit: int = 8) -> List[MenuItem]:
    query = (
        db.query(MenuItem)
        .join(Restaurant, MenuItem.restaurant_id == Restaurant.id)
        .options(joinedload(MenuItem.restaurant), joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(Restaurant.is_open == True, MenuItem.is_available == True)
    )
    if city:
        query = query.filter(func.lower(Restaurant.city) == city.lower())
    return query.order_by(MenuItem.rating.desc()).limit(limit).all()


def get_frequently_ordered_by_user(db: Session, user_id: int, limit: int = 6) -> List[MenuItem]:
    top_ids = (
        db.query(OrderItem.menu_item_id, func.sum(OrderItem.quantity).label("qty"))
        .join(Order, OrderItem.order_id == Order.id)
        .filter(Order.user_id == user_id)
        .group_by(OrderItem.menu_item_id)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(limit)
        .all()
    )
    ids = [r[0] for r in top_ids]
    if not ids:
        return []
    return (
        db.query(MenuItem)
        .options(joinedload(MenuItem.restaurant), joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(MenuItem.id.in_(ids))
        .all()
    )


def get_similar_dishes(db: Session, menu_item_id: str, limit: int = 6) -> List[MenuItem]:
    target = (
        db.query(MenuItem)
        .options(joinedload(MenuItem.restaurant))
        .filter(MenuItem.id == menu_item_id)
        .first()
    )
    if not target or not target.restaurant:
        return []
    return (
        db.query(MenuItem)
        .join(Restaurant, MenuItem.restaurant_id == Restaurant.id)
        .options(joinedload(MenuItem.restaurant), joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(
            MenuItem.id != menu_item_id,
            Restaurant.is_open == True,
            MenuItem.is_available == True,
            MenuItem.veg_type == target.veg_type,
            Restaurant.cuisine == target.restaurant.cuisine,
        )
        .order_by(MenuItem.rating.desc())
        .limit(limit)
        .all()
    )
