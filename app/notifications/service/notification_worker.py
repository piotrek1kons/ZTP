import time

from app.REST.data.database import SessionLocal
from app.notifications.data.notification_repository import get_ready_notifications
from app.notifications.service.notification_service import execute_notification


def process_ready_notifications(db) -> int:
    notifications = get_ready_notifications(db)

    for notification in notifications:
        execute_notification(db, notification.id)

    return len(notifications)


def run_worker(interval_seconds: int = 5) -> None:
    print(f"[WORKER] Started worker. Interval: {interval_seconds} s")

    while True:
        db = SessionLocal()
        try:
            processed = process_ready_notifications(db)
            if processed:
                print(f"[WORKER] Processed {processed} notifications.")
        except Exception as exc:
            print(f"[WORKER] Error: {exc}")
        finally:
            db.close()

        time.sleep(interval_seconds)