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


def test_cart_checkout_and_order_history(client, unique_product_code):
    product_response = client.post(
        "/api/v1/products",
        json={
            "name": unique_product_code,
            "category_id": 1,
            "price": 125.5,
            "available_quantity": 10,
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["id"]

    _register_and_login(client, f"{unique_product_code.lower()}@example.com")

    cart_response = client.get("/cart")
    assert cart_response.status_code == 200
    assert cart_response.json()["items_count"] == 0

    add_response = client.post(
        "/cart/items",
        json={"product_id": product_id, "quantity": 2},
    )
    assert add_response.status_code == 200
    assert add_response.json()["items_count"] == 1
    assert add_response.json()["total_amount"] == 251.0

    patch_response = client.patch(
        f"/cart/items/{add_response.json()['items'][0]['id']}",
        json={"quantity": 3},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["items"][0]["quantity"] == 3

    checkout_response = client.post("/cart/checkout")
    assert checkout_response.status_code == 201
    checkout_body = checkout_response.json()
    assert checkout_body["order_number"].startswith("ZAM-")
    assert checkout_body["items_count"] == 1
    assert checkout_body["total_amount"] == 376.5
    assert checkout_body["items"][0]["product_name"] == unique_product_code
    assert checkout_body["items"][0]["quantity"] == 3

    cart_after_checkout = client.get("/cart")
    assert cart_after_checkout.status_code == 200
    assert cart_after_checkout.json()["items_count"] == 0

    updated_product = client.get(f"/api/v1/products/{product_id}")
    assert updated_product.status_code == 200
    assert updated_product.json()["available_quantity"] == 7

    orders_response = client.get("/orders")
    assert orders_response.status_code == 200
    assert len(orders_response.json()) == 1

    order_id = orders_response.json()[0]["id"]
    order_details = client.get(f"/orders/{order_id}")
    assert order_details.status_code == 200
    assert order_details.json()["order_number"] == checkout_body["order_number"]
    assert order_details.json()["items"][0]["line_total"] == 376.5


def test_cart_rejects_float_and_overstock_quantities(client, unique_product_code):
    product_response = client.post(
        "/api/v1/products",
        json={
            "name": unique_product_code,
            "category_id": 1,
            "price": 20.0,
            "available_quantity": 2,
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["id"]

    _register_and_login(client, f"{unique_product_code.lower()}-float@example.com")

    float_response = client.post(
        "/cart/items",
        json={"product_id": product_id, "quantity": 1.5},
    )
    assert float_response.status_code == 422

    overstock_response = client.post(
        "/cart/items",
        json={"product_id": product_id, "quantity": 3},
    )
    assert overstock_response.status_code == 422