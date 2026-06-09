from sqlalchemy import select
from sqlalchemy.orm import Session

from app.notifications.model.notification_orm import NotificationORM
from app.notifications.model.notification_status import NotificationStatus


def add_notification(db: Session, notification: NotificationORM) -> NotificationORM:
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def get_notifications(db: Session) -> list[NotificationORM]:
    result = db.execute(select(NotificationORM).order_by(NotificationORM.id))
    return result.scalars().all()


def get_notification_by_id(db: Session, notification_id: int) -> NotificationORM | None:
    result = db.execute(select(NotificationORM).where(NotificationORM.id == notification_id))
    return result.scalars().first()


def get_ready_notifications(db: Session) -> list[NotificationORM]:
    from datetime import datetime, timezone

    now_utc = datetime.now(timezone.utc)

    return (
        db.query(NotificationORM)
        .filter(NotificationORM.status == NotificationStatus.PENDING.value)
        .filter(NotificationORM.scheduled_at <= now_utc)
        .order_by(NotificationORM.scheduled_at.asc())
        .all()
    )


def update_notification_status(
    db: Session,
    notification: NotificationORM,
    new_status: str,
) -> NotificationORM:
    notification.status = new_status
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def get_notification_or_raise(db: Session, notification_id: int) -> NotificationORM:
    from app.notifications.service.notification_validators import ResourceNotFoundError
    
    notification = get_notification_by_id(db, notification_id)
    if notification is None:
        raise ResourceNotFoundError("Notification does not exist.")
    return notification


def save_notification(db: Session, notification: NotificationORM) -> NotificationORM:
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def count_notifications_by_status(db: Session, status_value: str) -> int:
    return db.query(NotificationORM).filter(NotificationORM.status == status_value).count()


def count_notifications_by_status_and_channel(
    db: Session,
    status_value: str,
    channel_value: str,
) -> int:
    return (
        db.query(NotificationORM)
        .filter(NotificationORM.status == status_value)
        .filter(NotificationORM.channel == channel_value)
        .count()
    )
