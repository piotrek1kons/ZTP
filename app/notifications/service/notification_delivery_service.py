from email.message import EmailMessage
import smtplib

import requests

from app.notifications.model.notification_orm import NotificationORM

def send_email_notification(notification: NotificationORM) -> None:
    message = EmailMessage()
    message.set_content(notification.content)
    message["Subject"] = "Notification"
    message["From"] = "noreply@ztp.local"
    message["To"] = notification.recipient

    with smtplib.SMTP("localhost", 1025) as server:
        server.send_message(message)


def send_push_notification(notification: NotificationORM) -> None:
    response = requests.post(
        f"http://localhost:8088/{notification.recipient}",
        data=notification.content.encode("utf-8"),
        timeout=5,
    )
    response.raise_for_status()