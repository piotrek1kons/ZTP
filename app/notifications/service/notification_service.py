import secrets

from sqlalchemy.orm import Session

from app.notifications.data.notification_repository import (
    add_notification,
    get_notification_by_id,
    get_notifications,
    update_notification_status,
    get_notification_or_raise,
    save_notification,
)
from app.notifications.model.notification_orm import NotificationORM
from app.notifications.model.notification_schema import NotificationCreate
from app.notifications.model.notification_status import NotificationStatus
from app.notifications.service.notification_dispatcher import dispatch_notification
from app.notifications.service.notification_state_machine import can_transition
from app.notifications.service.notification_validators import (
    ResourceNotFoundError,
    StateTransitionError,
    validate_content,
    validate_recipient,
    validate_scheduled_at,
    validate_timezone,
    convert_to_utc,
)


def generate_idempotency_key() -> str:
    return f"notif_{secrets.token_urlsafe(24)}"


def list_all_notifications(db: Session):
    return get_notifications(db)


def get_notification_details(db: Session, notification_id: int):
    return get_notification_by_id(db, notification_id)


def create_notification(db: Session, notification_data: NotificationCreate) -> NotificationORM:
    validate_content(notification_data.content)
    validate_recipient(notification_data.recipient)
    validate_timezone(notification_data.timezone)
    validate_scheduled_at(notification_data.scheduled_at, notification_data.timezone)

    scheduled_at_utc = convert_to_utc(notification_data.scheduled_at, notification_data.timezone)
    stored_timezone = notification_data.timezone or "UTC"

    # Persist as a naive UTC timestamp in TIMESTAMP column.
    notification = NotificationORM(
        content=notification_data.content,
        channel=notification_data.channel.value,
        recipient=notification_data.recipient,
        scheduled_at=scheduled_at_utc.replace(tzinfo=None),
        timezone=stored_timezone,
        status=NotificationStatus.PENDING.value,
        idempotency_key=generate_idempotency_key(),
    )

    return add_notification(db, notification)


def update_status(db: Session, notification_id: int, new_status: NotificationStatus) -> NotificationORM:
    notification = get_notification_by_id(db, notification_id)
    if notification is None:
        raise ResourceNotFoundError("Notification does not exist.")

    current_status = NotificationStatus(notification.status)
    if not can_transition(current_status, new_status):
        raise StateTransitionError(
            f"Transition from {current_status.value} to {new_status.value} is not allowed."
        )

    return update_notification_status(db, notification, new_status.value)


def execute_notification(db: Session, notification_id: int) -> NotificationORM:

    #pobranie rekordu
    notification = get_notification_or_raise(db, notification_id)
    
    #sprawdzenie statusu powiadomienia
    current_status = NotificationStatus(notification.status)

    if current_status != NotificationStatus.PENDING:
        raise ValueError("Wykonać można wyłącznie powiadomienie w statusie PENDING.")

    try:
        #uruchomienie właściwego kanału wykonania
        dispatch_notification(notification)

        #aktualizacja statusu powiadomienia
        notification.status = NotificationStatus.SENT.value
    except Exception:
        notification.status = NotificationStatus.FAILED.value

    #zapis statusu do bazy danych
    return save_notification(db, notification)
