from datetime import datetime, timezone
from typing import Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models import Coupon, CouponRedemption


def validate_and_calculate_discount(
    db: Session,
    coupon_code: Optional[str],
    user_id: int,
    subtotal: float,
) -> Tuple[Optional[Coupon], float, str]:
    if not coupon_code or not coupon_code.strip():
        return None, 0.0, ""

    code = coupon_code.strip().upper()
    coupon = db.query(Coupon).filter(Coupon.code == code).first()
    if not coupon or not coupon.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Coupon '{code}' is invalid or inactive")

    now = datetime.now(timezone.utc)
    if coupon.expires_at:
        exp = coupon.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Coupon '{code}' has expired")

    if subtotal < float(coupon.min_order_amount):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Coupon '{code}' requires a minimum subtotal of ₹{float(coupon.min_order_amount):.0f}",
        )

    if coupon.one_time_per_user:
        used = (
            db.query(CouponRedemption)
            .filter(CouponRedemption.coupon_id == coupon.id, CouponRedemption.user_id == user_id)
            .first()
        )
        if used:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Coupon '{code}' has already been used on your account",
            )

    if coupon.discount_type == "percent":
        disc = round(subtotal * (float(coupon.discount_value) / 100.0), 2)
        if coupon.max_discount is not None:
            disc = min(disc, float(coupon.max_discount))
    else:
        disc = float(coupon.discount_value)

    disc = min(disc, subtotal)
    return coupon, round(disc, 2), f"Coupon {code} applied (-₹{disc:.2f})"
