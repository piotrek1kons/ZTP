from sqlalchemy.orm import Session

from app.cart.data.cart_repository import (
    get_order_by_id_for_user,
    get_orders_by_user_id,
    get_or_create_cart,
)
from app.cart.model.cart_schema import (
    OrderDashboardSummaryResponse,
    OrderListItemResponse,
    OrderResponse,
)
from app.cart.service.cart_service import _build_cart_response, _build_order_response, _build_order_list_item


def get_cart_query(db: Session, user_id: int):
    """
    Query: Get current cart for user
    """
    cart = get_or_create_cart(db, user_id)
    return _build_cart_response(cart)


def list_orders_query(db: Session, user_id: int) -> list[OrderListItemResponse]:
    """
    Query: List all orders for user
    """
    return [_build_order_list_item(order) for order in get_orders_by_user_id(db, user_id)]


def get_order_dashboard_summary(db: Session, user_id: int) -> OrderDashboardSummaryResponse:
    """
    Query: Dashboard summary for user orders
    """
    orders = get_orders_by_user_id(db, user_id)
    return OrderDashboardSummaryResponse(
        total_orders=len(orders),
        pending_orders=sum(1 for order in orders if order.status == "PENDING"),
        completed_orders=sum(1 for order in orders if order.status == "COMPLETED"),
        last_order=_build_order_list_item(orders[0]) if orders else None,
    )


def get_order_query(db: Session, user_id: int, order_id: int) -> OrderResponse | None:
    """
    Query: Get specific order details for user
    """
    order = get_order_by_id_for_user(db, order_id, user_id)
    if order is None:
        return None
    return _build_order_response(order)
