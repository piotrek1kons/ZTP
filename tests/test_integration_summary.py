from app.cart.data.cart_repository import is_command_already_processed
from app.notifications.data.notification_repository import get_notifications


def _register_and_login(client, email: str, password: str = "StrongPass123!"):
    register_response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
            "first_name": "Jan",
            "last_name": "Kowalski",
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )
    assert login_response.status_code == 200
    return login_response


def _create_product(client, unique_product_code, price=100.0, qty=10):
    resp = client.post(
        "/api/v1/products",
        json={
            "name": unique_product_code,
            "category_id": 1,
            "price": price,
            "available_quantity": qty,
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_a_registration_login(client):
    email = "testa@example.com"
    _register_and_login(client, email)


def test_b_add_product_to_cart(client, unique_product_code):
    product_id = _create_product(client, unique_product_code)
    _register_and_login(client, f"{unique_product_code.lower()}@example.com")
    add_resp = client.post("/cart/items", json={"product_id": product_id, "quantity": 2})
    assert add_resp.status_code == 200
    body = add_resp.json()
    assert body["items_count"] >= 1


def test_c_checkout_and_d_create_order(client, unique_product_code):
    product_id = _create_product(client, unique_product_code)
    _register_and_login(client, f"{unique_product_code.lower()}@example.com")
    client.post("/cart/items", json={"product_id": product_id, "quantity": 2})
    checkout_resp = client.post("/cart/checkout")
    assert checkout_resp.status_code == 201
    order = checkout_resp.json()
    assert order["order_number"].startswith("ZAM-")
    assert order["items_count"] >= 1


def test_e_complete_order_and_f_status_completed(client, unique_product_code):
    product_id = _create_product(client, unique_product_code)
    _register_and_login(client, f"{unique_product_code.lower()}@example.com")
    client.post("/cart/items", json={"product_id": product_id, "quantity": 1})
    checkout_resp = client.post("/cart/checkout")
    order_id = checkout_resp.json()["id"]

    idempotency_key = "test-e-001"
    complete_resp = client.post(f"/orders/{order_id}/complete", headers={"Idempotency-Key": idempotency_key})
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "COMPLETED"


def test_g_idempotency_key(client, unique_product_code):
    product_id = _create_product(client, unique_product_code)
    _register_and_login(client, f"{unique_product_code.lower()}@example.com")
    client.post("/cart/items", json={"product_id": product_id, "quantity": 1})
    checkout_resp = client.post("/cart/checkout")
    order_id = checkout_resp.json()["id"]

    key = "idempotency-test-001"
    first = client.post(f"/orders/{order_id}/complete", headers={"Idempotency-Key": key})
    assert first.status_code == 200
    second = client.post(f"/orders/{order_id}/complete", headers={"Idempotency-Key": key})
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_h_block_different_key_after_completed(client, unique_product_code):
    product_id = _create_product(client, unique_product_code)
    _register_and_login(client, f"{unique_product_code.lower()}@example.com")
    client.post("/cart/items", json={"product_id": product_id, "quantity": 1})
    checkout_resp = client.post("/cart/checkout")
    order_id = checkout_resp.json()["id"]

    client.post(f"/orders/{order_id}/complete", headers={"Idempotency-Key": "h-key-1"})
    second = client.post(f"/orders/{order_id}/complete", headers={"Idempotency-Key": "h-key-2"})
    assert second.status_code == 422


def test_i_notifications_created(client, unique_product_code, db_session):
    product_id = _create_product(client, unique_product_code)
    _register_and_login(client, f"{unique_product_code.lower()}@example.com")
    client.post("/cart/items", json={"product_id": product_id, "quantity": 2})
    checkout_resp = client.post("/cart/checkout")
    order_id = checkout_resp.json()["id"]

    key = "notif-test-001"
    complete_resp = client.post(f"/orders/{order_id}/complete", headers={"Idempotency-Key": key})
    assert complete_resp.status_code == 200

    notifications = get_notifications(db_session)
    channels = {n.channel for n in notifications}
    assert "EMAIL" in channels or "PUSH" in channels

    new_notifications = notifications[-2:]
    for notification in new_notifications:
        send_resp = client.post(f"/api/v1/notifications/{notification.id}/send-now")
        assert send_resp.status_code == 200
        assert send_resp.json()["status"] == "SENT"

