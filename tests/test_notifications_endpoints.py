def test_post_notifications_success(client):
    payload = {
        "content": "Przypomnienie o zajeciach",
        "channel": "EMAIL",
        "recipient": "student@example.com",
        "scheduled_at": "2030-01-01T10:00:00",
        "timezone": "Europe/Warsaw",
    }

    response = client.post("/api/v1/notifications", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["content"] == payload["content"]
    assert body["channel"] == payload["channel"]
    assert body["recipient"] == payload["recipient"]
    assert body["timezone"] == payload["timezone"]
    assert body["status"] == "PENDING"
    assert body["scheduled_at"] == "2030-01-01T09:00:00"
    assert body["idempotency_key"].startswith("notif_")
    assert body["created_at"]


def test_get_notifications_list(client):
    response = client.get("/api/v1/notifications")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_post_notifications_invalid_timezone(client):
    payload = {
        "content": "Przypomnienie",
        "channel": "PUSH",
        "recipient": "student@example.com",
        "scheduled_at": "2030-01-01T10:00:00",
        "timezone": "Europe/Invalid",
    }

    response = client.post("/api/v1/notifications", json=payload)

    assert response.status_code == 422
    assert "timezone" in response.json()["detail"].lower()


def test_post_notifications_utc_datetime_without_timezone(client):
    payload = {
        "content": "UTC reminder",
        "channel": "EMAIL",
        "recipient": "student@example.com",
        "scheduled_at": "2030-01-01T10:00:00Z",
    }

    response = client.post("/api/v1/notifications", json=payload)

    assert response.status_code == 422


def test_patch_notifications_status_transition(client):
    create_payload = {
        "content": "Status transition",
        "channel": "PUSH",
        "recipient": "user-1",
        "scheduled_at": "2031-06-01T08:00:00",
        "timezone": "UTC",
    }
    create_response = client.post("/api/v1/notifications", json=create_payload)
    assert create_response.status_code == 201
    notification_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/notifications/{notification_id}/status",
        json={"status": "SENT"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "SENT"


def test_patch_notifications_status_invalid_transition(client):
    create_payload = {
        "content": "Invalid transition",
        "channel": "PUSH",
        "recipient": "user-2",
        "scheduled_at": "2031-06-01T08:00:00",
        "timezone": "UTC",
    }
    create_response = client.post("/api/v1/notifications", json=create_payload)
    assert create_response.status_code == 201
    notification_id = create_response.json()["id"]

    first_transition = client.patch(
        f"/api/v1/notifications/{notification_id}/status",
        json={"status": "SENT"},
    )
    assert first_transition.status_code == 200

    second_transition = client.patch(
        f"/api/v1/notifications/{notification_id}/status",
        json={"status": "FAILED"},
    )

    assert second_transition.status_code == 409
    assert "not allowed" in second_transition.json()["detail"].lower()


def test_send_now_endpoint_marks_notification_sent(client, monkeypatch):
    from app.notifications.service import notification_service

    monkeypatch.setattr(notification_service, "dispatch_notification", lambda notification: None)

    create_payload = {
        "content": "Send now",
        "channel": "PUSH",
        "recipient": "topic-1",
        "scheduled_at": "2031-06-01T08:00:00",
        "timezone": "UTC",
    }
    create_response = client.post("/api/v1/notifications", json=create_payload)
    assert create_response.status_code == 201
    notification_id = create_response.json()["id"]

    response = client.post(f"/api/v1/notifications/{notification_id}/send-now")

    assert response.status_code == 200
    assert response.json()["status"] == "SENT"


def test_process_ready_endpoint_processes_due_notifications(client, db_session, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from app.notifications.model.notification_orm import NotificationORM
    from app.notifications.service import notification_service

    monkeypatch.setattr(notification_service, "dispatch_notification", lambda notification: None)

    create_payload = {
        "content": "Ready now",
        "channel": "EMAIL",
        "recipient": "student@example.com",
        "scheduled_at": "2031-01-01T08:00:00Z",
    }
    create_response = client.post("/api/v1/notifications", json=create_payload)
    assert create_response.status_code == 201

    notification_id = create_response.json()["id"]
    notification = db_session.get(NotificationORM, notification_id)
    notification.scheduled_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.add(notification)
    db_session.commit()

    response = client.post("/api/v1/notifications/process-ready")

    assert response.status_code == 200
    assert response.json()["processed_count"] >= 1


def test_send_email_integration(client, db_session):
    """Test rzeczywistego wysyłania wiadomości email do MailHog"""
    import requests
    from datetime import datetime, timedelta, timezone

    payload = {
        "content": "Test integracyjny - powiadomienie email",
        "channel": "EMAIL",
        "recipient": "test@example.com",
        "scheduled_at": "2026-05-13T11:00:00",
        "timezone": "UTC",
    }

    response = client.post("/api/v1/notifications", json=payload)
    assert response.status_code == 201
    notification_id = response.json()["id"]

    response = client.post(f"/api/v1/notifications/{notification_id}/send-now")
    assert response.status_code == 200
    assert response.json()["status"] == "SENT"

    import time
    time.sleep(1)  

    mailhog_response = requests.get("http://localhost:8025/api/v2/messages")
    assert mailhog_response.status_code == 200
    messages = mailhog_response.json()["items"]
    
    found = any(
        "Test integracyjny - powiadomienie email" in (msg.get("Content", {}).get("Body", ""))
        for msg in messages
    )
    assert found, "Powiadomienie email nie znalezione w MailHog"


def test_send_push_integration(client, db_session):
    """Test rzeczywistego wysyłania powiadomienia PUSH do ntfy"""
    import time

    payload = {
        "content": "Test integracyjny - powiadomienie push",
        "channel": "PUSH",
        "recipient": "test",
        "scheduled_at": "2026-05-13T11:00:00",
        "timezone": "UTC",
    }

    response = client.post("/api/v1/notifications", json=payload)
    assert response.status_code == 201
    notification_id = response.json()["id"]

    response = client.post(f"/api/v1/notifications/{notification_id}/send-now")
    assert response.status_code == 200
    assert response.json()["status"] == "SENT"

    time.sleep(1)  
    
    import requests
    ntfy_response = requests.get(
        "http://localhost:8088/test/json",
        params={"poll": "1"},
        timeout=3
    )
    assert ntfy_response.status_code == 200
    
    found = False
    for line in ntfy_response.text.strip().split("\n"):
        if line.strip() and "Test integracyjny - powiadomienie push" in line:
            found = True
            break
    
    assert found, "Powiadomienie push nie znalezione w ntfy"
    print("✓ Powiadomienie PUSH znalezione w ntfy: http://localhost:8088/test")


def test_process_ready_with_email_integration(client, db_session):
    """Test przetwarzania wsadowego z rzeczywistym wysyłaniem email"""
    from datetime import datetime, timedelta, timezone
    from app.notifications.model.notification_orm import NotificationORM
    import requests
    import time

    payload = {
        "content": "Batch email test",
        "channel": "EMAIL",
        "recipient": "batch@example.com",
        "scheduled_at": "2026-05-13T11:00:00",
        "timezone": "UTC",
    }

    response = client.post("/api/v1/notifications", json=payload)
    assert response.status_code == 201
    notification_id = response.json()["id"]

    notification = db_session.get(NotificationORM, notification_id)
    notification.scheduled_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.add(notification)
    db_session.commit()

    response = client.post("/api/v1/notifications/process-ready")
    assert response.status_code == 200
    assert response.json()["processed_count"] >= 1

    time.sleep(1)

    mailhog_response = requests.get("http://localhost:8025/api/v2/messages")
    assert mailhog_response.status_code == 200
    messages = mailhog_response.json()["items"]
    
    found = any(
        "Batch email test" in (msg.get("Content", {}).get("Body", ""))
        for msg in messages
    )
    assert found, "Powiadomienie batch email nie znalezione w MailHog"


def test_process_ready_with_push_integration(client, db_session):
    """Test przetwarzania wsadowego z rzeczywistym wysyłaniem push"""
    from datetime import datetime, timedelta, timezone
    from app.notifications.model.notification_orm import NotificationORM
    import requests
    import time

    payload = {
        "content": "Batch push test",
        "channel": "PUSH",
        "recipient": "test",
        "scheduled_at": "2026-05-13T11:00:00",
        "timezone": "UTC",
    }

    response = client.post("/api/v1/notifications", json=payload)
    assert response.status_code == 201
    notification_id = response.json()["id"]

    notification = db_session.get(NotificationORM, notification_id)
    notification.scheduled_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.add(notification)
    db_session.commit()

    response = client.post("/api/v1/notifications/process-ready")
    assert response.status_code == 200
    assert response.json()["processed_count"] >= 1

    time.sleep(1)

    ntfy_response = requests.get(
        "http://localhost:8088/test/json",
        params={"poll": "1"},
        timeout=3
    )
    assert ntfy_response.status_code == 200
    
    found = False
    for line in ntfy_response.text.strip().split("\n"):
        if line.strip() and "Batch push test" in line:
            found = True
            break
    
    assert found, "Powiadomienie batch push nie znalezione w ntfy"
    print("✓ Powiadomienie PUSH batch znalezione w ntfy: http://localhost:8088/test")


def test_metrics_endpoint_returns_prometheus_format(client):
    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "# HELP notifications_sent_total" in body
    assert "# TYPE notifications_by_channel gauge" in body
    assert 'notifications_by_channel{status="PENDING",channel="EMAIL"}' in body


def test_idempotency_key_is_unique_for_different_notifications(client):
    payload_a = {
        "content": "Key check A",
        "channel": "EMAIL",
        "recipient": "a@example.com",
        "scheduled_at": "2030-01-01T10:00:00",
        "timezone": "UTC",
    }
    payload_b = {
        "content": "Key check B",
        "channel": "PUSH",
        "recipient": "topic-a",
        "scheduled_at": "2030-01-01T10:05:00",
        "timezone": "UTC",
    }

    response_a = client.post("/api/v1/notifications", json=payload_a)
    response_b = client.post("/api/v1/notifications", json=payload_b)

    assert response_a.status_code == 201
    assert response_b.status_code == 201
    key_a = response_a.json()["idempotency_key"]
    key_b = response_b.json()["idempotency_key"]
    assert key_a != key_b
