import asyncio
import logging
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Order, OrderStatusHistory

logger = logging.getLogger("twiggy.simulator")

ORDER_TRANSITIONS = [
    ("Pending", "Confirmed", "Restaurant confirmed your order (Simulated)."),
    ("Confirmed", "Preparing", "Chef is preparing your fresh meal (Simulated)."),
    ("Preparing", "Ready for Pickup", "Order packed and ready for delivery partner (Simulated)."),
    ("Ready for Pickup", "Picked Up", "Delivery partner picked up your order (Simulated)."),
    ("Picked Up", "Out for Delivery", "Delivery partner is on the way to your address (Simulated)."),
    ("Out for Delivery", "Delivered", "Order delivered! Enjoy your meal (Simulated)."),
]

TRANSITION_MAP = {cur: (nxt, note) for cur, nxt, note in ORDER_TRANSITIONS}


def advance_orders_once() -> int:
    """Advance all active orders by one simulated state."""
    db = SessionLocal()
    updated = 0
    try:
        active_orders = (
            db.query(Order)
            .filter(Order.status.in_(list(TRANSITION_MAP.keys())))
            .all()
        )
        for order in active_orders:
            nxt, note = TRANSITION_MAP[order.status]
            order.status = nxt
            if order.estimated_delivery_minutes > 5 and nxt not in ("Delivered",):
                order.estimated_delivery_minutes = max(2, order.estimated_delivery_minutes - 5)
            elif nxt == "Delivered":
                order.estimated_delivery_minutes = 0
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    status=nxt,
                    note=note,
                    is_simulated=True,
                )
            )
            updated += 1
        if updated:
            db.commit()
    except Exception as exc:
        logger.exception("Error advancing simulated orders: %s", exc)
        db.rollback()
    finally:
        db.close()
    return updated


async def run_order_simulator_loop():
    settings = get_settings()
    if not settings.ORDER_SIM_ENABLED:
        return
    interval = max(3, settings.ORDER_SIM_INTERVAL_SECONDS)
    logger.info("Order simulator started (interval=%ss)", interval)
    while True:
        await asyncio.sleep(interval)
        await asyncio.to_thread(advance_orders_once)
