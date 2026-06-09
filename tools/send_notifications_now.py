from datetime import datetime, timezone, timedelta

from app.REST.data.database import SessionLocal
from app.notifications.model.notification_schema import NotificationCreate
from app.notifications.model.notification_channel import NotificationChannel
from app.notifications.service.notification_service import (
    create_notification,
    execute_notification,
)


def create_and_send():
    db = SessionLocal()
    try:
        scheduled_at = datetime.now(timezone.utc) + timedelta(seconds=1)

        email = NotificationCreate(
            content="Test email from local script",
            channel=NotificationChannel.EMAIL,
            recipient="test@example.com",
            scheduled_at=scheduled_at,
            timezone="UTC",
        )
        email_obj = create_notification(db=db, notification_data=email)

        push = NotificationCreate(
            content="Test push from local script",
            channel=NotificationChannel.PUSH,
            recipient="test-topic",
            scheduled_at=scheduled_at,
            timezone="UTC",
        )
        push_obj = create_notification(db=db, notification_data=push)

        db.commit()

        # Execute (dispatch) immediately
        execute_notification(db=db, notification_id=email_obj.id)
        execute_notification(db=db, notification_id=push_obj.id)

        print("Dispatched notifications:", email_obj.id, push_obj.id)
    finally:
        db.close()


if __name__ == "__main__":
    create_and_send()
