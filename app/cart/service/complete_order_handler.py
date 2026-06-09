from sqlalchemy.orm import Session

from app.cart.data.cart_repository import (
    is_command_already_processed,
    get_order_by_id_for_user,
    add_processed_command,
)
from app.cart.model.cart_schema import OrderResponse
from app.cart.service.complete_order_command import CompleteOrderCommand
from app.cart.service.order_state_machine import OrderStatus, validate_status_transition
from app.cart.service.cart_service import _build_order_response
from app.cart.service.order_notification_service import create_order_completed_notifications
from app.cart.service.cart_validators import ResourceNotFoundError


def handle_complete_order(
    db: Session,
    command: CompleteOrderCommand,
) -> OrderResponse:
    # Sprawdzenie czy command został już wcześniej wykonany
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
        # Zwrócenie aktualnego zamówienia bez ponownego wykonywania operacji
        return _build_order_response(order)

    # Pobranie zamówienia użytkownika
    order = get_order_by_id_for_user(
        db=db,
        order_id=command.order_id,
        user_id=command.user_id,
    )

    if order is None:
        raise ResourceNotFoundError("Order does not exist.")

    # Sprawdzenie poprawności przejścia statusu
    validate_status_transition(
        current_status=order.status,
        new_status=OrderStatus.COMPLETED,
    )

    # Zmiana statusu zamówienia na COMPLETED
    order.status = OrderStatus.COMPLETED
    db.add(order)
    db.flush()

    # Zapis wykonanej operacji w processed_commands
    add_processed_command(
        db=db,
        command_name=command.command_name,
        idempotency_key=command.idempotency_key,
        user_id=command.user_id,
    )

    # Utworzenie notyfikacji EMAIL oraz PUSH
    create_order_completed_notifications(
        db=db,
        order=order,
        notify_email=command.notify_email,
        notify_push=command.notify_push,
    )

    db.commit()
    db.refresh(order)

    # Zwrócenie zaktualizowanego zamówienia
    return _build_order_response(order)
