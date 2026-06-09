from datetime import datetime

from sqlalchemy.orm import Session

from app.REST.data.product_repository import get_product_by_id

from ..data.cart_repository import (
    add_cart_item,
    create_cart,
    delete_cart_item,
    get_cart_by_user_id,
    get_cart_item_by_cart_and_product,
    get_cart_item_by_id_for_user,
    get_or_create_cart,
    get_order_by_id_for_user,
    get_orders_by_user_id,
    update_cart_item_quantity,
)
from ..model.cart_schema import (
    CartItemCreate,
    CartItemResponse,
    CartItemUpdate,
    CartResponse,
    CartItemProductResponse,
    OrderItemResponse,
    OrderListItemResponse,
    OrderResponse,
)
from .cart_validators import ResourceNotFoundError, ValidationError, validate_requested_quantity_available


def _build_cart_item_response(item) -> CartItemResponse:
    return CartItemResponse(
        id=item.id,
        product=CartItemProductResponse(
            id=item.product.id,
            name=item.product.name,
            category=item.product.category,
            price=item.product.price,
            available_quantity=item.product.available_quantity,
        ),
        quantity=item.quantity,
        line_total=item.quantity * item.product.price,
    )


def _build_cart_response(cart) -> CartResponse:
    items = [_build_cart_item_response(item) for item in cart.items]
    return CartResponse(
        id=cart.id,
        user_id=cart.user_id,
        items=items,
        items_count=len(items),
        total_amount=sum(item.line_total for item in items),
        created_at=cart.created_at,
        updated_at=cart.updated_at,
    )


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


def _build_order_list_item(order) -> OrderListItemResponse:
    return OrderListItemResponse(
        id=order.id,
        order_number=order.order_number,
        status=order.status,
        items_count=order.items_count,
        total_amount=order.total_amount,
        created_at=order.created_at,
    )


def get_cart(db: Session, user_id: int) -> CartResponse:
    cart = get_or_create_cart(db, user_id)
    return _build_cart_response(cart)


def add_item_to_cart(db: Session, user_id: int, payload: CartItemCreate) -> CartResponse:
    try:
        cart = get_or_create_cart(db, user_id)
        product = get_product_by_id(db, payload.product_id)
        if product is None:
            raise ResourceNotFoundError("Product does not exist.")

        existing_item = get_cart_item_by_cart_and_product(db, cart.id, product.id)
        requested_quantity = payload.quantity + (existing_item.quantity if existing_item is not None else 0)
        validate_requested_quantity_available(product.available_quantity, requested_quantity)

        if existing_item is not None:
            update_cart_item_quantity(db, existing_item, requested_quantity)
        else:
            add_cart_item(db, cart.id, product.id, payload.quantity)

        cart.updated_at = datetime.now()
        db.add(cart)
        db.commit()
        refreshed_cart = get_cart_by_user_id(db, user_id)
        if refreshed_cart is None:
            raise ResourceNotFoundError("Cart does not exist.")
        return _build_cart_response(refreshed_cart)
    except Exception:
        db.rollback()
        raise


def update_item_quantity(db: Session, user_id: int, item_id: int, payload: CartItemUpdate) -> CartResponse:
    try:
        item = get_cart_item_by_id_for_user(db, item_id, user_id)
        if item is None:
            raise ResourceNotFoundError("Cart item does not exist.")

        validate_requested_quantity_available(item.product.available_quantity, payload.quantity)
        update_cart_item_quantity(db, item, payload.quantity)
        item.cart.updated_at = datetime.now()
        db.add(item.cart)
        db.commit()

        refreshed_cart = get_cart_by_user_id(db, user_id)
        if refreshed_cart is None:
            raise ResourceNotFoundError("Cart does not exist.")
        return _build_cart_response(refreshed_cart)
    except Exception:
        db.rollback()
        raise


def remove_item_from_cart(db: Session, user_id: int, item_id: int) -> CartResponse:
    try:
        item = get_cart_item_by_id_for_user(db, item_id, user_id)
        if item is None:
            raise ResourceNotFoundError("Cart item does not exist.")

        delete_cart_item(db, item)
        item.cart.updated_at = datetime.now()
        db.add(item.cart)
        db.commit()

        refreshed_cart = get_cart_by_user_id(db, user_id)
        if refreshed_cart is None:
            raise ResourceNotFoundError("Cart does not exist.")
        return _build_cart_response(refreshed_cart)
    except Exception:
        db.rollback()
        raise


def list_orders(db: Session, user_id: int) -> list[OrderListItemResponse]:
    return [_build_order_list_item(order) for order in get_orders_by_user_id(db, user_id)]


def get_order(db: Session, user_id: int, order_id: int) -> OrderResponse | None:
    order = get_order_by_id_for_user(db, order_id, user_id)
    if order is None:
        return None
    return _build_order_response(order)