import json
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from app.api.auth import build_user_profile
from app.api.deps import require_roles
from app.api.orders import _serialize_order
from app.core.database import get_db
from app.models import Coupon, MenuItem, Order, OrderStatusHistory, Restaurant, User
from app.schemas.schemas import (
    AdminAnalyticsOut,
    AdminMenuItemUpdate,
    AdminOrderStatusUpdate,
    AdminRestaurantUpdate,
    CouponCreate,
    CouponOut,
    OrderOut,
    UserProfileOut,
)
from app.services.order_simulator import is_valid_transition
from dataset.seed import ingest_dataset

router = APIRouter(prefix="/api/v1/admin", tags=["Admin Dashboard"])
admin_dep = Depends(require_roles("platform_admin", "restaurant_admin"))
platform_admin_dep = Depends(require_roles("platform_admin"))


@router.get("/analytics", response_model=AdminAnalyticsOut)
def get_analytics(_: User = admin_dep, db: Session = Depends(get_db)):
    total_orders = db.query(func.count(Order.id)).scalar() or 0
    total_customers = db.query(func.count(User.id)).filter(User.role == "customer").scalar() or 0
    total_restaurants = db.query(func.count(Restaurant.id)).scalar() or 0
    total_revenue = float(
        db.query(func.coalesce(func.sum(Order.total_amount), 0)).filter(Order.status != "CANCELLED").scalar() or 0.0
    )
    active_orders = (
        db.query(func.count(Order.id))
        .filter(Order.status.notin_(["DELIVERED", "CANCELLED", "FAILED"]))
        .scalar()
        or 0
    )
    return AdminAnalyticsOut(
        total_orders=total_orders,
        total_customers=total_customers,
        total_restaurants=total_restaurants,
        total_revenue=round(total_revenue, 2),
        active_orders=active_orders,
    )


@router.get("/orders", response_model=List[OrderOut])
def list_all_orders(_: User = admin_dep, db: Session = Depends(get_db)):
    orders = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
        .order_by(Order.created_at.desc())
        .limit(50)
        .all()
    )
    return [_serialize_order(o) for o in orders]


@router.patch("/orders/{order_id}/status", response_model=OrderOut)
def update_order_status(
    order_id: str,
    payload: AdminOrderStatusUpdate,
    _: User = admin_dep,
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    next_status = payload.status.strip().upper()
    if not is_valid_transition(order.status, next_status):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {order.status} to {next_status}",
        )
    order.status = next_status
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=next_status,
            note=payload.note or f"Status updated to {next_status} by admin",
            is_simulated=False,
        )
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.patch("/restaurants/{restaurant_id}")
def update_restaurant(
    restaurant_id: str,
    payload: AdminRestaurantUpdate,
    _: User = admin_dep,
    db: Session = Depends(get_db),
):
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    if payload.is_open is not None:
        rest.is_open = payload.is_open
    if payload.rating is not None:
        rest.rating = payload.rating
    db.commit()
    return {"id": rest.id, "name": rest.name, "is_open": rest.is_open, "rating": float(rest.rating)}


@router.patch("/menu/{menu_item_id}")
def update_menu_item(
    menu_item_id: str,
    payload: AdminMenuItemUpdate,
    _: User = admin_dep,
    db: Session = Depends(get_db),
):
    item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")
    if payload.is_available is not None:
        item.is_available = payload.is_available
    if payload.price is not None:
        item.price = payload.price
    db.commit()
    return {"id": item.id, "name": item.name, "is_available": item.is_available, "price": float(item.price)}


@router.get("/users", response_model=List[UserProfileOut])
def list_users(_: User = platform_admin_dep, db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at.desc()).limit(100).all()
    return [build_user_profile(u) for u in users]


@router.get("/coupons", response_model=List[CouponOut])
def list_coupons(_: User = admin_dep, db: Session = Depends(get_db)):
    coupons = db.query(Coupon).order_by(Coupon.created_at.desc()).all()
    return [
        CouponOut(
            id=c.id,
            code=c.code,
            description=c.description,
            discount_type=c.discount_type,
            discount_value=float(c.discount_value),
            min_order_amount=float(c.min_order_amount),
            max_discount=float(c.max_discount) if c.max_discount is not None else None,
            one_time_per_user=c.one_time_per_user,
            is_active=c.is_active,
            expires_at=c.expires_at,
        )
        for c in coupons
    ]


@router.post("/coupons", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
def create_coupon(payload: CouponCreate, _: User = platform_admin_dep, db: Session = Depends(get_db)):
    code = payload.code.strip().upper()
    if db.query(Coupon).filter(Coupon.code == code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Coupon {code} already exists")
    c = Coupon(
        code=code,
        description=payload.description,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        min_order_amount=payload.min_order_amount,
        max_discount=payload.max_discount,
        one_time_per_user=payload.one_time_per_user,
        is_active=True,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return CouponOut(
        id=c.id,
        code=c.code,
        description=c.description,
        discount_type=c.discount_type,
        discount_value=float(c.discount_value),
        min_order_amount=float(c.min_order_amount),
        max_discount=float(c.max_discount) if c.max_discount is not None else None,
        one_time_per_user=c.one_time_per_user,
        is_active=c.is_active,
        expires_at=c.expires_at,
    )


@router.post("/dataset/import")
async def import_dataset(
    restaurants_file: UploadFile = File(...),
    dishes_file: UploadFile = File(...),
    reset_existing: bool = False,
    _: User = platform_admin_dep,
    db: Session = Depends(get_db),
):
    """Protected dataset upload/import mechanism (platform_admin only)."""
    try:
        rest_data: List[Dict[str, Any]] = json.loads((await restaurants_file.read()).decode("utf-8"))
        dishes_data: List[Dict[str, Any]] = json.loads((await dishes_file.read()).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid JSON dataset file: {exc}")

    stats = ingest_dataset(db, rest_data, dishes_data, reset_existing=reset_existing)
    return {"status": "ok", **stats}
