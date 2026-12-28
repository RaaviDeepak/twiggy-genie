from typing import Optional
from app.models import Address, Cart, Restaurant
from app.schemas.schemas import PricingBreakdown
from app.services.geo_service import calculate_delivery_eta_minutes

GST_RATE = 0.05
BASE_DELIVERY_FEE = 29.0
FREE_DELIVERY_THRESHOLD = 499.0
HIGH_VALUE_ORDER_THRESHOLD = 2000.0


def calculate_cart_pricing(
    cart: Optional[Cart],
    restaurant: Optional[Restaurant] = None,
    address: Optional[Address] = None,
    discount_amount: float = 0.0,
) -> PricingBreakdown:
    if not cart or not cart.items:
        return PricingBreakdown(
            subtotal=0.0,
            tax_amount=0.0,
            delivery_fee=0.0,
            discount_amount=0.0,
            total_amount=0.0,
            estimated_delivery_minutes=0,
            requires_extra_confirmation=False,
        )

    subtotal = round(sum(float(item.unit_price) * item.quantity for item in cart.items), 2)
    taxable = max(0.0, subtotal - discount_amount)
    tax_amount = round(taxable * GST_RATE, 2)
    delivery_fee = 0.0 if subtotal >= FREE_DELIVERY_THRESHOLD else BASE_DELIVERY_FEE
    total_amount = round(max(0.0, subtotal - discount_amount) + tax_amount + delivery_fee, 2)

    max_prep = max((item.menu_item.prep_minutes for item in cart.items if item.menu_item), default=15)
    if restaurant:
        eta = calculate_delivery_eta_minutes(
            prep_minutes=max_prep,
            rest_lat=restaurant.lat,
            rest_lng=restaurant.lng,
            user_lat=address.lat if address else None,
            user_lng=address.lng if address else None,
            city=address.city if address else restaurant.city,
        )
    else:
        eta = max_prep + 12

    return PricingBreakdown(
        subtotal=subtotal,
        tax_amount=tax_amount,
        delivery_fee=delivery_fee,
        discount_amount=round(discount_amount, 2),
        total_amount=total_amount,
        estimated_delivery_minutes=eta,
        requires_extra_confirmation=total_amount > HIGH_VALUE_ORDER_THRESHOLD,
    )
