import asyncio
import json
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from app.api.cart import _get_default_address, _get_or_create_cart, _serialize_cart
from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models import (
    Address,
    CartItem,
    Order,
    OrderItem,
    OrderStatusHistory,
    User,
)
from app.schemas.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    OrderItemOut,
    OrderOut,
    OrderStatusHistoryOut,
    OrderTrackOut,
    PlaceOrderRequest,
)
from app.services.pricing_service import HIGH_VALUE_ORDER_THRESHOLD, calculate_cart_pricing

router = APIRouter(prefix="/api/orders", tags=["Orders"])

CANCELLABLE_STATUSES = {"Pending", "Confirmed", "Preparing"}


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


def _resolve_address(db: Session, user_id: int, address_id: Optional[int], delivery_address: Optional[str]) -> tuple[Optional[Address], str]:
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
    cart_out = _serialize_cart(db, cart, current_user.id)
    pricing = calculate_cart_pricing(cart, cart.restaurant, addr)
    msg = "Checkout validated and ready for order confirmation."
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
        message=msg,
    )


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user confirmation (confirmed=true) is required before placing an order.",
        )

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

    addr, addr_text = _resolve_address(db, current_user.id, payload.address_id, payload.delivery_address)
    pricing = calculate_cart_pricing(cart, cart.restaurant, addr)

    if pricing.requires_extra_confirmation and not payload.confirmed_over_2000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order total ₹{pricing.total_amount:.2f} exceeds ₹2000. Explicit high-value confirmation (confirmed_over_2000=true) is required.",
        )

    order_id = f"TWG-{uuid.uuid4().hex[:8].upper()}"
    order = Order(
        id=order_id,
        user_id=current_user.id,
        restaurant_id=cart.restaurant_id,
        address_id=addr.id if addr else None,
        delivery_address_snapshot=addr_text,
        status="Pending",
        subtotal=pricing.subtotal,
        tax_amount=pricing.tax_amount,
        delivery_fee=pricing.delivery_fee,
        discount_amount=pricing.discount_amount,
        total_amount=pricing.total_amount,
        payment_method=payload.payment_method,
        payment_status="PAID_MOCK",
        estimated_delivery_minutes=pricing.estimated_delivery_minutes,
        confirmed_over_2000=payload.confirmed_over_2000,
        notes=payload.notes.strip(),
    )
    db.add(order)
    db.flush()

    for ci in cart.items:
        line_total = round(float(ci.unit_price) * ci.quantity, 2)
        db.add(
            OrderItem(
                order_id=order_id,
                menu_item_id=ci.menu_item_id,
                item_name_snapshot=ci.menu_item.name,
                quantity=ci.quantity,
                unit_price=float(ci.unit_price),
                total_price=line_total,
                customizations=ci.customizations or "",
            )
        )

    db.add(
        OrderStatusHistory(
            order_id=order_id,
            status="Pending",
            note="Order received and awaiting restaurant confirmation (Simulated Delivery).",
            is_simulated=True,
        )
    )

    # Clear cart after order placement
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    db.commit()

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

    order.status = "Cancelled"
    order.payment_status = "REFUNDED_MOCK"
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="Cancelled",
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
                if order.status in ("Delivered", "Cancelled", "Failed"):
                    return
            finally:
                db.close()
            await asyncio.sleep(3)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
