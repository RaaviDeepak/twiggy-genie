import asyncio
import json
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from app.api.cart import _get_default_address, _get_or_create_cart, _serialize_cart
from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models import (
    Address,
    CartItem,
    CouponRedemption,
    Order,
    OrderItem,
    OrderStatusHistory,
    User,
)
from app.schemas.schemas import (
    CartOut,
    CheckoutRequest,
    CheckoutResponse,
    OrderItemOut,
    OrderOut,
    OrderStatusHistoryOut,
    OrderTrackOut,
    PlaceOrderRequest,
)
from app.services.coupon_service import validate_and_calculate_discount
from app.services.pricing_service import HIGH_VALUE_ORDER_THRESHOLD, calculate_cart_pricing

router = APIRouter(prefix="/api/v1/orders", tags=["Orders"])

CANCELLABLE_STATUSES = {"PENDING", "CONFIRMED", "PREPARING"}


def _serialize_order(order: Order) -> OrderOut:
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name if order.restaurant else order.restaurant_id,
        delivery_address=order.delivery_address_snapshot,
        status=order.status,
        subtotal=float(order.subtotal),
        tax_amount=float(order.tax_amount),
        delivery_fee=float(order.delivery_fee),
        discount_amount=float(order.discount_amount),
        total_amount=float(order.total_amount),
        coupon_code=order.coupon_code,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        estimated_delivery_minutes=order.estimated_delivery_minutes,
        is_simulated_delivery=True,
        notes=order.notes or "",
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=[
            OrderItemOut(
                id=oi.id,
                menu_item_id=oi.menu_item_id,
                item_name=oi.item_name_snapshot,
                quantity=oi.quantity,
                unit_price=float(oi.unit_price),
                total_price=float(oi.total_price),
                customizations=oi.customizations or "",
            )
            for oi in order.items
        ],
        status_history=[
            OrderStatusHistoryOut(
                status=h.status,
                note=h.note,
                is_simulated=h.is_simulated,
                created_at=h.created_at,
            )
            for h in order.status_history
        ],
    )


def _resolve_address(
    db: Session, user_id: int, address_id: Optional[int], delivery_address: Optional[str]
) -> tuple[Optional[Address], str]:
    addr = None
    if address_id is not None:
        addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user_id).first()
        if not addr:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery address not found")
    else:
        addr = _get_default_address(db, user_id)

    if delivery_address and delivery_address.strip():
        return addr, delivery_address.strip()
    if addr:
        return addr, f"{addr.label}: {addr.address_line}, {addr.city}" + (f" - {addr.pincode}" if addr.pincode else "")
    return None, "Default City Delivery Address"


@router.post("/checkout", response_model=CheckoutResponse)
def checkout(
    payload: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your cart is empty")
    if not cart.restaurant or not cart.restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Restaurant is currently closed")

    for ci in cart.items:
        if not ci.menu_item or not ci.menu_item.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Item {ci.menu_item.name if ci.menu_item else ci.menu_item_id} is no longer available",
            )

    addr, addr_text = _resolve_address(db, current_user.id, payload.address_id, payload.delivery_address)
    base_pricing = calculate_cart_pricing(cart, cart.restaurant, addr)
    coupon, discount, coupon_msg = validate_and_calculate_discount(
        db, payload.coupon_code, current_user.id, base_pricing.subtotal
    )
    cart_out = _serialize_cart(db, cart, current_user.id, discount_amount=discount)
    pricing = cart_out.pricing

    msg = "Checkout validated and ready for order confirmation."
    if coupon_msg:
        msg = f"{coupon_msg}. {msg}"
    if pricing.requires_extra_confirmation:
        msg = f"Total ₹{pricing.total_amount:.2f} exceeds ₹{HIGH_VALUE_ORDER_THRESHOLD:.0f}. Please confirm explicitly before placing the order."

    return CheckoutResponse(
        valid=True,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant.name,
        delivery_address=addr_text,
        items=cart_out.items,
        pricing=pricing,
        requires_extra_confirmation=pricing.requires_extra_confirmation,
        coupon_code=coupon.code if coupon else None,
        message=msg,
    )


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    payload: PlaceOrderRequest,
    idempotency_key_header: Optional[str] = Header(None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user confirmation (confirmed=true) is required before placing an order.",
        )

    idem_key = (payload.idempotency_key or idempotency_key_header or "").strip() or None
    if idem_key:
        existing_order = (
            db.query(Order)
            .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
            .filter(Order.user_id == current_user.id, Order.idempotency_key == idem_key)
            .first()
        )
        if existing_order:
            return _serialize_order(existing_order)

    cart = _get_or_create_cart(db, current_user.id)
    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot place order with an empty cart")
    if not cart.restaurant or not cart.restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Restaurant is currently closed")

    for ci in cart.items:
        if not ci.menu_item or not ci.menu_item.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Item {ci.menu_item.name if ci.menu_item else ci.menu_item_id} is unavailable",
            )
        # Re-sync unit price from authoritative MenuItem price
        ci.unit_price = float(ci.menu_item.price)

    addr, addr_text = _resolve_address(db, current_user.id, payload.address_id, payload.delivery_address)
    base_pricing = calculate_cart_pricing(cart, cart.restaurant, addr)
    coupon, discount, _ = validate_and_calculate_discount(
        db, payload.coupon_code, current_user.id, base_pricing.subtotal
    )
    pricing = calculate_cart_pricing(cart, cart.restaurant, addr, discount_amount=discount)

    if pricing.requires_extra_confirmation and not payload.confirmed_over_2000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order total ₹{pricing.total_amount:.2f} exceeds ₹2000. Explicit high-value confirmation (confirmed_over_2000=true) is required.",
        )

    order_id = f"TWG-{uuid.uuid4().hex[:8].upper()}"
    try:
        order = Order(
            id=order_id,
            user_id=current_user.id,
            restaurant_id=cart.restaurant_id,
            address_id=addr.id if addr else None,
            delivery_address_snapshot=addr_text,
            status="PENDING",
            subtotal=pricing.subtotal,
            tax_amount=pricing.tax_amount,
            delivery_fee=pricing.delivery_fee,
            discount_amount=pricing.discount_amount,
            total_amount=pricing.total_amount,
            coupon_code=coupon.code if coupon else None,
            idempotency_key=idem_key,
            payment_method=payload.payment_method,
            payment_status="PAID_MOCK",
            estimated_delivery_minutes=pricing.estimated_delivery_minutes,
            confirmed_over_2000=payload.confirmed_over_2000,
            notes=payload.notes.strip(),
        )
        db.add(order)
        db.flush()

        for ci in cart.items:
            unit_p = float(ci.menu_item.price)
            line_total = round(unit_p * ci.quantity, 2)
            db.add(
                OrderItem(
                    order_id=order_id,
                    menu_item_id=ci.menu_item_id,
                    item_name_snapshot=ci.menu_item.name,
                    quantity=ci.quantity,
                    unit_price=unit_p,
                    total_price=line_total,
                    customizations=ci.customizations or "",
                )
            )

        if coupon:
            db.add(CouponRedemption(coupon_id=coupon.id, user_id=current_user.id, order_id=order_id))

        db.add(
            OrderStatusHistory(
                order_id=order_id,
                status="PENDING",
                note="Order received and awaiting restaurant confirmation (Simulated Delivery).",
                is_simulated=True,
            )
        )

        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        cart.restaurant_id = None
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Order transaction failed: {exc}")

    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
        .filter(Order.id == order_id)
        .first()
    )
    return _serialize_order(order)


@router.get("", response_model=List[OrderOut])
def get_order_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [_serialize_order(o) for o in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order_details(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _serialize_order(order)


@router.get("/{order_id}/receipt")
def get_order_receipt(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items))
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return {
        "receipt_number": f"RCPT-{order.id}",
        "order_id": order.id,
        "issued_at": order.created_at.isoformat(),
        "customer_name": current_user.full_name,
        "restaurant": order.restaurant.name if order.restaurant else order.restaurant_id,
        "delivery_address": order.delivery_address_snapshot,
        "items": [
            {
                "name": i.item_name_snapshot,
                "quantity": i.quantity,
                "unit_price": float(i.unit_price),
                "total_price": float(i.total_price),
            }
            for i in order.items
        ],
        "subtotal": float(order.subtotal),
        "discount": float(order.discount_amount),
        "coupon_code": order.coupon_code,
        "gst_5_percent": float(order.tax_amount),
        "delivery_fee": float(order.delivery_fee),
        "total_paid": float(order.total_amount),
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
    }


@router.post("/{order_id}/reorder", response_model=CartOut)
def reorder_previous(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items).joinedload(OrderItem.menu_item))
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if not order.restaurant or not order.restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Restaurant is currently closed")

    cart = _get_or_create_cart(db, current_user.id)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = order.restaurant_id
    added = 0
    for oi in order.items:
        if oi.menu_item and oi.menu_item.is_available:
            db.add(
                CartItem(
                    cart_id=cart.id,
                    menu_item_id=oi.menu_item_id,
                    quantity=oi.quantity,
                    customizations=oi.customizations or "",
                    unit_price=float(oi.menu_item.price),
                )
            )
            added += 1
    if added == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="None of the items from this order are available")
    db.commit()
    db.expire_all()
    cart = _get_or_create_cart(db, current_user.id)
    return _serialize_cart(db, cart, current_user.id)


@router.get("/{order_id}/track", response_model=OrderTrackOut)
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.status_history))
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    latest_note = order.status_history[-1].note if order.status_history else ""
    return OrderTrackOut(
        order_id=order.id,
        status=order.status,
        estimated_delivery_minutes=order.estimated_delivery_minutes,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name if order.restaurant else order.restaurant_id,
        is_simulated_delivery=True,
        current_note=latest_note,
        status_history=[
            OrderStatusHistoryOut(
                status=h.status,
                note=h.note,
                is_simulated=h.is_simulated,
                created_at=h.created_at,
            )
            for h in order.status_history
        ],
    )


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items), joinedload(Order.status_history))
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order in '{order.status}' state can no longer be cancelled.",
        )

    order.status = "CANCELLED"
    order.payment_status = "REFUNDED_MOCK"
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="CANCELLED",
            note="Order cancelled by customer. Mock refund initiated.",
            is_simulated=True,
        )
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.get("/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    current_user: User = Depends(get_current_user),
):
    async def event_generator():
        last_status = None
        last_count = -1
        for _ in range(120):
            db = SessionLocal()
            try:
                order = (
                    db.query(Order)
                    .options(joinedload(Order.restaurant), joinedload(Order.status_history))
                    .filter(Order.id == order_id, Order.user_id == current_user.id)
                    .first()
                )
                if not order:
                    yield f"event: error\ndata: {json.dumps({'detail': 'Order not found'})}\n\n"
                    return
                if order.status != last_status or len(order.status_history) != last_count:
                    last_status = order.status
                    last_count = len(order.status_history)
                    payload = {
                        "order_id": order.id,
                        "status": order.status,
                        "estimated_delivery_minutes": order.estimated_delivery_minutes,
                        "is_simulated_delivery": True,
                        "status_history": [
                            {
                                "status": h.status,
                                "note": h.note,
                                "is_simulated": h.is_simulated,
                                "created_at": h.created_at.isoformat(),
                            }
                            for h in order.status_history
                        ],
                    }
                    yield f"event: status\ndata: {json.dumps(payload)}\n\n"
                if order.status in ("DELIVERED", "CANCELLED", "FAILED"):
                    return
            finally:
                db.close()
            await asyncio.sleep(3)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
