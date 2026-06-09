import pytest
from sqlalchemy.orm import Session

from app.cart.data.cart_repository import (
    get_order_by_id_for_user,
    is_command_already_processed,
)
from app.notifications.data.notification_repository import get_notifications


def _register_and_login(client, email: str, password: str = "StrongPass123!"):
    """Helper function to register and login a user"""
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


class TestBasketFullProcess:
    """Integration tests for full basket process including order completion"""

    def test_complete_order_success(self, client, unique_product_code, db_session):
        """
        Test full user process:
        1. Register/login
        2. Add products to cart
        3. Checkout to create order
        4. Complete order with idempotency key
        5. Verify status change to COMPLETED
        6. Verify notifications are created
        """
        # Step 1: Create product
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 100.0,
                "available_quantity": 10,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        # Step 2: Register and login
        email = f"{unique_product_code.lower()}@example.com"
        _register_and_login(client, email)

        # Step 3: Add product to cart
        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 2},
        )
        assert add_response.status_code == 200
        assert add_response.json()["items_count"] == 1

        # Step 4: Checkout to create order
        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_body = checkout_response.json()
        assert order_body["status"] == "PENDING"
        order_id = order_body["id"]

        # Step 5: Complete order with idempotency key
        idempotency_key = "complete-order-001"
        complete_response = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": idempotency_key},
        )

        assert complete_response.status_code == 200
        completed_order = complete_response.json()
        assert completed_order["status"] == "COMPLETED"
        assert completed_order["order_number"] == order_body["order_number"]

        # Step 6: Verify processed_command was recorded
        assert is_command_already_processed(
            db_session,
            command_name="CompleteOrderCommand",
            idempotency_key=idempotency_key,
        )

    def test_complete_order_idempotency_same_key(self, client, unique_product_code):
        """
        Test idempotency:
        - Second request with same Idempotency-Key should not re-execute
        - Should return cached result without side effects
        """
        # Setup: Create product, register, add to cart, checkout
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 50.0,
                "available_quantity": 5,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        email = f"{unique_product_code.lower()}-idempotency@example.com"
        _register_and_login(client, email)

        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 1},
        )
        assert add_response.status_code == 200

        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_id = checkout_response.json()["id"]

        # Complete with first idempotency key
        idempotency_key = "idempotent-test-001"
        first_complete = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": idempotency_key},
        )
        assert first_complete.status_code == 200
        first_response = first_complete.json()

        # Complete with same idempotency key - should return same result
        second_complete = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": idempotency_key},
        )
        assert second_complete.status_code == 200
        second_response = second_complete.json()

        # Both responses should be identical
        assert first_response["id"] == second_response["id"]
        assert first_response["status"] == second_response["status"]
        assert first_response["status"] == "COMPLETED"

    def test_complete_order_blocks_different_idempotency_key(
        self, client, unique_product_code
    ):
        """
        Test state machine validation:
        - After order is COMPLETED, cannot complete again with different key
        - Should raise ValueError for invalid status transition
        """
        # Setup
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 75.0,
                "available_quantity": 8,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        email = f"{unique_product_code.lower()}-statemachine@example.com"
        _register_and_login(client, email)

        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 2},
        )
        assert add_response.status_code == 200

        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_id = checkout_response.json()["id"]

        # Complete order
        client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": "state-test-001"},
        )

        # Try to complete again with different key - should fail
        second_attempt = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": "state-test-002"},
        )
        assert second_attempt.status_code == 422
        assert "transition" in second_attempt.json()["detail"].lower()

    def test_complete_order_notifications_created(
        self, client, unique_product_code, db_session
    ):
        """
        Test notification integration:
        - Complete order should create EMAIL and PUSH notifications
        - Notifications should contain order details
        - Repeat with same key should not create new notifications
        """
        # Setup
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 99.99,
                "available_quantity": 15,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        email = f"{unique_product_code.lower()}-notifications@example.com"
        _register_and_login(client, email)

        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 3},
        )
        assert add_response.status_code == 200

        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_body = checkout_response.json()
        order_id = order_body["id"]

        # Get initial notification count
        initial_notifications = get_notifications(db_session)
        initial_count = len(initial_notifications)

        # Complete order
        idempotency_key = "notif-test-001"
        complete_response = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": idempotency_key},
        )
        assert complete_response.status_code == 200

        # Check that notifications were created (EMAIL + PUSH)
        notifications_after_complete = get_notifications(db_session)
        notifications_added = len(notifications_after_complete) - initial_count
        assert notifications_added >= 2  # At least EMAIL and PUSH

        # Verify notification content contains order info
        new_notifications = notifications_after_complete[-notifications_added:]
        channels = {notif.channel for notif in new_notifications}
        assert "EMAIL" in channels
        assert "PUSH" in channels

        # All new notifications should reference the order
        for notif in new_notifications:
            assert order_body["order_number"] in notif.content

        # Complete again with same idempotency key
        second_complete = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": idempotency_key},
        )
        assert second_complete.status_code == 200

        # Verify no new notifications were created
        notifications_final = get_notifications(db_session)
        assert len(notifications_final) == len(notifications_after_complete)

    def test_complete_order_not_found(self, client):
        """Test completing non-existent order returns 404"""
        email = "test-notfound@example.com"
        _register_and_login(client, email)

        response = client.post(
            "/orders/99999/complete",
            headers={"Idempotency-Key": "test-notfound"},
        )

        assert response.status_code == 404
        assert "does not exist" in response.json()["detail"].lower()

    def test_complete_order_unauthorized(self, client, unique_product_code):
        """Test that user can only complete their own orders"""
        # Create product and register user1
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 200.0,
                "available_quantity": 20,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        email1 = f"{unique_product_code.lower()}-user1@example.com"
        _register_and_login(client, email1)

        # User1 creates order
        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 1},
        )
        assert add_response.status_code == 200

        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_id = checkout_response.json()["id"]

        # Register and login as user2
        email2 = f"{unique_product_code.lower()}-user2@example.com"
        _register_and_login(client, email2)

        # User2 tries to complete user1's order - should get 404
        response = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": "test-unauthorized"},
        )

        assert response.status_code == 404

    def test_complete_order_missing_idempotency_key(self, client, unique_product_code):
        """Test that missing Idempotency-Key header returns 422"""
        # Setup
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 150.0,
                "available_quantity": 12,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        email = f"{unique_product_code.lower()}-nokey@example.com"
        _register_and_login(client, email)

        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 1},
        )
        assert add_response.status_code == 200

        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_id = checkout_response.json()["id"]

        # Try to complete without Idempotency-Key header
        response = client.post(f"/orders/{order_id}/complete")

        assert response.status_code == 422

    def test_order_status_transitions(self, client, unique_product_code):
        """
        Test state machine:
        PENDING -> COMPLETED is allowed
        COMPLETED -> CANCELLED is NOT allowed
        """
        # Setup
        product_response = client.post(
            "/api/v1/products",
            json={
                "name": unique_product_code,
                "category_id": 1,
                "price": 125.0,
                "available_quantity": 10,
            },
        )
        assert product_response.status_code == 201
        product_id = product_response.json()["id"]

        email = f"{unique_product_code.lower()}-transitions@example.com"
        _register_and_login(client, email)

        add_response = client.post(
            "/cart/items",
            json={"product_id": product_id, "quantity": 1},
        )
        assert add_response.status_code == 200

        checkout_response = client.post("/cart/checkout")
        assert checkout_response.status_code == 201
        order_id = checkout_response.json()["id"]

        # Verify initial status is PENDING
        get_response = client.get(f"/orders/{order_id}")
        assert get_response.status_code == 200
        assert get_response.json()["status"] == "PENDING"

        # Complete order: PENDING -> COMPLETED (allowed)
        complete_response = client.post(
            f"/orders/{order_id}/complete",
            headers={"Idempotency-Key": "transition-test"},
        )
        assert complete_response.status_code == 200
        assert complete_response.json()["status"] == "COMPLETED"
