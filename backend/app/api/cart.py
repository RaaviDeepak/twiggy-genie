from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Address, Cart, CartItem, MenuItem, User
from app.schemas.schemas import (
    CartItemAdd,
    CartItemOut,
    CartItemUpdate,
    CartOut,
    CouponValidateOut,
    CouponValidateRequest,
    PricingBreakdown,
)
from app.services.coupon_service import validate_and_calculate_discount
from app.services.pricing_service import calculate_cart_pricing

router = APIRouter(prefix="/api/v1/cart", tags=["Cart & Coupons"])


def _get_or_create_cart(db: Session, user_id: int) -> Cart:
    cart = (
        db.query(Cart)
        .options(
            joinedload(Cart.restaurant),
            joinedload(Cart.items).joinedload(CartItem.menu_item).joinedload(MenuItem.allergens),
        )
        .filter(Cart.user_id == user_id)
        .first()
    )
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _get_default_address(db: Session, user_id: int) -> Optional[Address]:
    addr = db.query(Address).filter(Address.user_id == user_id, Address.is_default == True).first()
    if not addr:
        addr = db.query(Address).filter(Address.user_id == user_id).first()
    return addr


def _serialize_cart(db: Session, cart: Cart, user_id: int, discount_amount: float = 0.0) -> CartOut:
    addr = _get_default_address(db, user_id)
    pricing = calculate_cart_pricing(cart, cart.restaurant, addr, discount_amount=discount_amount)
    items_out = []
    rest_name = cart.restaurant.name if cart.restaurant else None
    for ci in cart.items:
        mi = ci.menu_item
        if not mi:
            continue
        items_out.append(
            CartItemOut(
                id=ci.id,
                menu_item_id=ci.menu_item_id,
                name=mi.name,
                restaurant_id=mi.restaurant_id,
                restaurant_name=rest_name or "",
                veg_type=mi.veg_type,
                spice_level=mi.spice_level,
                quantity=ci.quantity,
                unit_price=float(mi.price),
                line_total=round(float(mi.price) * ci.quantity, 2),
                customizations=ci.customizations or "",
                image_url=mi.image_url,
                allergens=[a.allergen_name for a in mi.allergens],
            )
        )
    return CartOut(
        restaurant_id=cart.restaurant_id,
        restaurant_name=rest_name,
        items=items_out,
        pricing=pricing,
    )


@router.get("", response_model=CartOut)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = _get_or_create_cart(db, current_user.id)
    return _serialize_cart(db, cart, current_user.id)


@router.post("/items", response_model=CartOut)
def add_to_cart(
    payload: CartItemAdd,
    replace_cart: bool = Query(False, description="Clear existing cart if from a different restaurant"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu_item = (
        db.query(MenuItem)
        .options(joinedload(MenuItem.restaurant))
        .filter(MenuItem.id == payload.menu_item_id)
        .first()
    )
    if not menu_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Menu item {payload.menu_item_id} not found")
    if not menu_item.is_available:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{menu_item.name} is currently unavailable")
    if not menu_item.restaurant or not menu_item.restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant {menu_item.restaurant.name if menu_item.restaurant else ''} is currently closed and not accepting orders",
        )

    cart = _get_or_create_cart(db, current_user.id)
    if cart.restaurant_id and cart.restaurant_id != menu_item.restaurant_id and cart.items:
        if not replace_cart:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cart contains items from {cart.restaurant.name if cart.restaurant else cart.restaurant_id}. Clear cart or pass replace_cart=true to switch restaurants.",
            )
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        cart.restaurant_id = None
        db.flush()

    cart.restaurant_id = menu_item.restaurant_id
    custom = payload.customizations.strip()
    existing_item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.menu_item_id == menu_item.id,
            CartItem.customizations == custom,
        )
        .first()
    )
    if existing_item:
        existing_item.quantity += payload.quantity
        existing_item.unit_price = float(menu_item.price)
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                menu_item_id=menu_item.id,
                quantity=payload.quantity,
                customizations=custom,
                unit_price=float(menu_item.price),
            )
        )
    db.commit()
    db.expire_all()
    cart = _get_or_create_cart(db, current_user.id)
    return _serialize_cart(db, cart, current_user.id)


@router.patch("/items/{cart_item_id}", response_model=CartOut)
def update_cart_item(
    cart_item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    ci = db.query(CartItem).filter(CartItem.id == cart_item_id, CartItem.cart_id == cart.id).first()
    if not ci:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    if payload.quantity is not None:
        if payload.quantity == 0:
            db.delete(ci)
        else:
            ci.quantity = payload.quantity
    if payload.customizations is not None and (payload.quantity is None or payload.quantity > 0):
        ci.customizations = payload.customizations.strip()

    db.commit()
    db.expire_all()
    cart = _get_or_create_cart(db, current_user.id)
    if not cart.items:
        cart.restaurant_id = None
        db.commit()
    return _serialize_cart(db, cart, current_user.id)


@router.delete("/items/{cart_item_id}", response_model=CartOut)
def remove_from_cart(
    cart_item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    ci = db.query(CartItem).filter(CartItem.id == cart_item_id, CartItem.cart_id == cart.id).first()
    if not ci:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    db.delete(ci)
    db.commit()
    db.expire_all()
    cart = _get_or_create_cart(db, current_user.id)
    if not cart.items:
        cart.restaurant_id = None
        db.commit()
    return _serialize_cart(db, cart, current_user.id)


@router.delete("", response_model=CartOut)
def clear_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = _get_or_create_cart(db, current_user.id)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    db.commit()
    db.expire_all()
    cart = _get_or_create_cart(db, current_user.id)
    return _serialize_cart(db, cart, current_user.id)


@router.get("/calculate", response_model=PricingBreakdown)
def calculate_cart_total(
    coupon_code: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    addr = _get_default_address(db, current_user.id)
    base = calculate_cart_pricing(cart, cart.restaurant, addr)
    discount = 0.0
    if coupon_code and base.subtotal > 0:
        _, discount, _ = validate_and_calculate_discount(db, coupon_code, current_user.id, base.subtotal)
    return calculate_cart_pricing(cart, cart.restaurant, addr, discount_amount=discount)


@router.post("/coupon/validate", response_model=CouponValidateOut)
def validate_coupon(
    payload: CouponValidateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Add items to cart before applying a coupon")
    addr = _get_default_address(db, current_user.id)
    base = calculate_cart_pricing(cart, cart.restaurant, addr)
    coupon, discount, msg = validate_and_calculate_discount(db, payload.code, current_user.id, base.subtotal)
    pricing = calculate_cart_pricing(cart, cart.restaurant, addr, discount_amount=discount)
    return CouponValidateOut(
        valid=True,
        code=coupon.code if coupon else payload.code.upper(),
        discount_amount=discount,
        message=msg,
        pricing=pricing,
    )
