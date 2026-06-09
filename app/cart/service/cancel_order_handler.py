from sqlalchemy.orm import Session

from app.cart.data.cart_repository import (
    is_command_already_processed,
    get_order_by_id_for_user,
    add_processed_command,
)
from app.cart.model.cart_schema import OrderResponse
from app.cart.service.cancel_order_command import CancelOrderCommand
from app.cart.service.order_state_machine import OrderStatus, validate_status_transition
from app.cart.service.cart_service import _build_order_response
from app.cart.service.cart_validators import ResourceNotFoundError


def handle_cancel_order(
    db: Session,
    command: CancelOrderCommand,
) -> OrderResponse:
    # Idempotency: jeśli już wykonano, zwróć aktualny stan
    if is_command_already_processed(
        db=db,
        command_name=command.command_name,
        idempotency_key=command.idempotency_key,
    ):
        order = get_order_by_id_for_user(
            db=db,
            order_id=command.order_id,
            user_id=command.user_id,
        )
        if order is None:
            raise ResourceNotFoundError("Order does not exist.")
        return _build_order_response(order)

    order = get_order_by_id_for_user(
        db=db,
        order_id=command.order_id,
        user_id=command.user_id,
    )

    if order is None:
        raise ResourceNotFoundError("Order does not exist.")

    # Validate transition to CANCELLED
    validate_status_transition(
        current_status=order.status,
        new_status=OrderStatus.CANCELLED,
    )

    order.status = OrderStatus.CANCELLED
    db.add(order)
    db.flush()

    add_processed_command(
        db=db,
        command_name=command.command_name,
        idempotency_key=command.idempotency_key,
        user_id=command.user_id,
    )

    db.commit()
    db.refresh(order)

    return _build_order_response(order)
