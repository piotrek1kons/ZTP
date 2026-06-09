from app.REST.data.database import SessionLocal
from app.notifications.model.notification_orm import NotificationORM


def print_notifications():
    db = SessionLocal()
    try:
        notifications = db.query(NotificationORM).order_by(NotificationORM.id).all()
        if not notifications:
            print("No notifications found in database.")
            return
        for n in notifications:
            print(f"id={n.id} channel={n.channel} recipient={n.recipient} status={n.status} content={n.content}")
    finally:
        db.close()


if __name__ == "__main__":
    print_notifications()
