from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.cart.model.order_orm import OrderORM
from app.notifications.model.notification_channel import NotificationChannel
from app.notifications.model.notification_schema import NotificationCreate
from app.notifications.service.notification_service import create_notification


def create_order_completed_notifications(
    db: Session,
    order: OrderORM,
    notify_email: bool = True,
    notify_push: bool = True,
) -> None:
    """
    Creates EMAIL and PUSH notifications when order is completed.
    """
    scheduled_at = datetime.now(timezone.utc) + timedelta(seconds=1)

    content = (
        f"Zamówienie {order.order_number} zostało zakończone. "
        f"Liczba artykułów: {order.items_count}. "
        f"Suma do zapłaty: {order.total_amount} PLN. "
        f"Status: {order.status}."
    )

    if notify_email:
        user_email = order.user.email if order.user else "user@example.com"
        email_notification = NotificationCreate(
            content=content,
            channel=NotificationChannel.EMAIL,
            recipient=user_email,
            scheduled_at=scheduled_at,
            timezone="UTC",
        )
        create_notification(db=db, notification_data=email_notification)

    if notify_push:
        push_notification = NotificationCreate(
            content=content,
            channel=NotificationChannel.PUSH,
            recipient="order-updates",
            scheduled_at=scheduled_at,
            timezone="UTC",
        )
        create_notification(db=db, notification_data=push_notification)
