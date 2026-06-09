from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.REST.model.product_orm import ProductORM

from ..model.cart_schema import OrderItemResponse, OrderResponse
from ..data.cart_repository import (
    add_order_item,
    clear_cart_items,
    create_order,
    get_cart_by_user_id,
    get_order_by_id_for_user,
    get_product_for_update,
    update_order_number,
)
from .cart_validators import ResourceNotFoundError, ValidationError, validate_cart_not_empty


@dataclass(frozen=True)
class CheckoutCommand:
    user_id: int


def _generate_order_number(order_id: int) -> str:
    today = datetime.now().strftime("%Y%m%d")
    return f"ZAM-{today}-{order_id:06d}"


def _build_order_response(order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        user_id=order.user_id,
        order_number=order.order_number,
        status=order.status,
        items_count=order.items_count,
        total_amount=order.total_amount,
        items=[
            OrderItemResponse(
                id=item.id,
                product_id=item.product_id,
                product_name=item.product_name,
                product_price=item.product_price,
                quantity=item.quantity,
                line_total=item.line_total,
            )
            for item in order.items
        ],
        created_at=order.created_at,
    )


def handle_checkout(db: Session, command: CheckoutCommand) -> OrderResponse:
    try:
        cart = get_cart_by_user_id(db, command.user_id)
        if cart is None:
            raise ValidationError("Cart cannot be checked out when it is empty.")

        validate_cart_not_empty(len(cart.items))

        # items_count should be total quantity of items, not number of distinct cart lines
        total_items_count = sum(item.quantity for item in cart.items)
        order = create_order(
            db=db,
            user_id=command.user_id,
            total_amount=0,
            items_count=total_items_count,
        )
        update_order_number(db, order, _generate_order_number(order.id))

        total_amount = 0.0
        for item in cart.items:
            product = get_product_for_update(db, item.product_id)
            if product is None:
                raise ResourceNotFoundError("Product does not exist.")

            if product.available_quantity < item.quantity:
                raise ValidationError(
                    f"Requested quantity exceeds available stock for product {product.id}."
                )

            product.available_quantity -= item.quantity
            db.add(product)

            line_total = product.price * item.quantity
            total_amount += line_total

            add_order_item(
                db=db,
                order_id=order.id,
                product_id=product.id,
                product_name=product.name,
                product_price=product.price,
                quantity=item.quantity,
                line_total=line_total,
            )

        order.total_amount = total_amount
        db.add(order)
        cart.updated_at = datetime.now()
        db.add(cart)
        clear_cart_items(db, cart.id)
        db.commit()

        refreshed_order = get_order_by_id_for_user(db, order.id, command.user_id)
        if refreshed_order is None:
            raise ResourceNotFoundError("Order does not exist.")

        return _build_order_response(refreshed_order)
    except Exception:
        db.rollback()
        raise