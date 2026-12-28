from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import MenuItem, MenuItemAllergen, Restaurant, User
from app.schemas.schemas import MenuItemOut, RestaurantDetailOut, RestaurantOut
from app.services.geo_service import calculate_delivery_eta_minutes
from app.services.recommendation_service import (
    get_frequently_ordered_by_user,
    get_personalized_recommendations,
    get_popular_dishes,
    get_similar_dishes,
)

router = APIRouter(prefix="/api/v1", tags=["Restaurants, Menu & Recommendations"])


def _to_restaurant_out(r: Restaurant) -> RestaurantOut:
    eta = calculate_delivery_eta_minutes(15, r.lat, r.lng, city=r.city)
    return RestaurantOut(
        id=r.id,
        name=r.name,
        city=r.city,
        cuisine=r.cuisine,
        description=r.description,
        lat=r.lat,
        lng=r.lng,
        rating=float(r.rating),
        open_hours=r.open_hours,
        is_open=r.is_open,
        price_band=r.price_band,
        image_url=r.image_url,
        estimated_delivery_minutes=eta,
    )


def _to_menu_item_out(item: MenuItem, rest: Optional[Restaurant] = None) -> MenuItemOut:
    r = rest or item.restaurant
    eta = (
        calculate_delivery_eta_minutes(item.prep_minutes, r.lat, r.lng, city=r.city)
        if r
        else item.prep_minutes + 12
    )
    return MenuItemOut(
        id=item.id,
        restaurant_id=item.restaurant_id,
        restaurant_name=r.name if r else None,
        restaurant_city=r.city if r else None,
        restaurant_cuisine=r.cuisine if r else None,
        restaurant_is_open=r.is_open if r else None,
        name=item.name,
        description=item.description,
        veg_type=item.veg_type,
        jain_friendly=item.jain_friendly,
        spice_level=item.spice_level,
        price=float(item.price),
        prep_minutes=item.prep_minutes,
        estimated_delivery_minutes=eta,
        rating=float(item.rating),
        is_available=item.is_available,
        ingredients_known=item.ingredients_known,
        allergens=[a.allergen_name for a in item.allergens],
        ingredients=[i.ingredient_name for i in item.ingredients],
        image_url=item.image_url,
    )


@router.get("/restaurants", response_model=List[RestaurantOut])
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: Optional[float] = Query(None, ge=0, le=5),
    is_open: Optional[bool] = None,
    max_price_band: Optional[int] = Query(None, ge=1, le=4),
    q: Optional[str] = None,
    limit: int = Query(30, ge=1, le=120),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Restaurant)
    if city:
        query = query.filter(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine:
        query = query.filter(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)
    if is_open is not None:
        query = query.filter(Restaurant.is_open == is_open)
    if max_price_band is not None:
        query = query.filter(Restaurant.price_band <= max_price_band)
    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            func.lower(Restaurant.name).like(pattern)
            | func.lower(Restaurant.cuisine).like(pattern)
            | func.lower(Restaurant.description).like(pattern)
        )

    restaurants = query.order_by(Restaurant.rating.desc(), Restaurant.id.asc()).offset(offset).limit(limit).all()
    return [_to_restaurant_out(r) for r in restaurants]


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantDetailOut)
def get_restaurant_details(restaurant_id: str, db: Session = Depends(get_db)):
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Restaurant {restaurant_id} not found")
    items = (
        db.query(MenuItem)
        .options(joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(MenuItem.restaurant_id == restaurant_id)
        .order_by(MenuItem.rating.desc(), MenuItem.id.asc())
        .all()
    )
    base = _to_restaurant_out(rest)
    return RestaurantDetailOut(
        **base.model_dump(),
        menu_items=[_to_menu_item_out(item, rest) for item in items],
    )


@router.get("/restaurants/{restaurant_id}/menu", response_model=List[MenuItemOut])
def get_restaurant_menu(restaurant_id: str, db: Session = Depends(get_db)):
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Restaurant {restaurant_id} not found")
    items = (
        db.query(MenuItem)
        .options(joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(MenuItem.restaurant_id == restaurant_id)
        .order_by(MenuItem.rating.desc(), MenuItem.id.asc())
        .all()
    )
    return [_to_menu_item_out(item, rest) for item in items]


@router.get("/menu/search", response_model=List[MenuItemOut])
def search_menu(
    q: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    restaurant_id: Optional[str] = None,
    max_price: Optional[float] = Query(None, ge=0),
    min_price: Optional[float] = Query(None, ge=0),
    veg_type: Optional[str] = None,
    jain_friendly: Optional[bool] = None,
    min_spice: Optional[int] = Query(None, ge=0, le=5),
    max_spice: Optional[int] = Query(None, ge=0, le=5),
    exclude_allergens: Optional[str] = Query(None, description="Comma-separated allergens to exclude"),
    max_delivery_minutes: Optional[int] = Query(None, ge=1),
    is_open_only: bool = True,
    available_only: bool = True,
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = (
        db.query(MenuItem)
        .join(Restaurant, MenuItem.restaurant_id == Restaurant.id)
        .options(joinedload(MenuItem.restaurant), joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
    )

    if is_open_only:
        query = query.filter(Restaurant.is_open == True)
    if available_only:
        query = query.filter(MenuItem.is_available == True)
    if restaurant_id:
        query = query.filter(MenuItem.restaurant_id == restaurant_id)
    if city:
        query = query.filter(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine:
        query = query.filter(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if max_price is not None:
        query = query.filter(MenuItem.price <= max_price)
    if min_price is not None:
        query = query.filter(MenuItem.price >= min_price)
    if veg_type:
        vt = veg_type.strip().lower()
        if vt in ("veg", "vegan"):
            query = query.filter(MenuItem.veg_type == "veg")
        elif vt in ("egg", "nonveg"):
            query = query.filter(MenuItem.veg_type == vt)
    if jain_friendly is True:
        query = query.filter(MenuItem.jain_friendly == True, MenuItem.veg_type == "veg")
    if min_spice is not None:
        query = query.filter(MenuItem.spice_level >= min_spice)
    if max_spice is not None:
        query = query.filter(MenuItem.spice_level <= max_spice)
    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            func.lower(MenuItem.name).like(pattern)
            | func.lower(MenuItem.description).like(pattern)
            | func.lower(Restaurant.cuisine).like(pattern)
            | func.lower(Restaurant.name).like(pattern)
        )

    excluded = [a.strip().lower() for a in (exclude_allergens or "").split(",") if a.strip()]
    if excluded:
        query = query.filter(MenuItem.ingredients_known == True)
        bad_ids = (
            db.query(MenuItemAllergen.menu_item_id)
            .filter(func.lower(MenuItemAllergen.allergen_name).in_(excluded))
        )
        query = query.filter(~MenuItem.id.in_(bad_ids))

    if veg_type and veg_type.strip().lower() == "vegan":
        query = query.filter(MenuItem.ingredients_known == True)
        animal_ids = (
            db.query(MenuItemAllergen.menu_item_id)
            .filter(func.lower(MenuItemAllergen.allergen_name).in_(["dairy", "egg", "shellfish"]))
        )
        query = query.filter(~MenuItem.id.in_(animal_ids))

    candidates = query.order_by(MenuItem.rating.desc(), MenuItem.price.asc()).limit(limit * 4).all()

    results: List[MenuItemOut] = []
    for item in candidates:
        out = _to_menu_item_out(item)
        if max_delivery_minutes is not None and (out.estimated_delivery_minutes or 999) > max_delivery_minutes:
            continue
        results.append(out)
        if len(results) >= limit:
            break
    return results


@router.get("/menu/{menu_item_id}", response_model=MenuItemOut)
def get_menu_item_details(menu_item_id: str, db: Session = Depends(get_db)):
    item = (
        db.query(MenuItem)
        .options(joinedload(MenuItem.restaurant), joinedload(MenuItem.allergens), joinedload(MenuItem.ingredients))
        .filter(MenuItem.id == menu_item_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Menu item {menu_item_id} not found")
    return _to_menu_item_out(item)


@router.get("/recommendations/popular", response_model=List[MenuItemOut])
def popular_dishes(city: Optional[str] = None, limit: int = Query(8, ge=1, le=20), db: Session = Depends(get_db)):
    return [_to_menu_item_out(i) for i in get_popular_dishes(db, city=city, limit=limit)]


@router.get("/recommendations/personalized", response_model=List[MenuItemOut])
def personalized_dishes(
    limit: int = Query(8, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [_to_menu_item_out(i) for i in get_personalized_recommendations(db, current_user, limit=limit)]


@router.get("/recommendations/frequently-ordered", response_model=List[MenuItemOut])
def frequently_ordered_dishes(
    limit: int = Query(6, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [_to_menu_item_out(i) for i in get_frequently_ordered_by_user(db, current_user.id, limit=limit)]


@router.get("/recommendations/similar/{menu_item_id}", response_model=List[MenuItemOut])
def similar_dishes(menu_item_id: str, limit: int = Query(6, ge=1, le=20), db: Session = Depends(get_db)):
    return [_to_menu_item_out(i) for i in get_similar_dishes(db, menu_item_id, limit=limit)]
