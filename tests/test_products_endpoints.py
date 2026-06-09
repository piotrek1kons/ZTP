def test_post_products_success(client, unique_product_code):
    payload = {
        "name": unique_product_code,
        "category_id": 1,
        "price": 500.0,
        "available_quantity": 7,
    }

    response = client.post("/api/v1/products", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == payload["name"]
    assert body["category"]["id"] == payload["category_id"]
    assert body["price"] == payload["price"]
    assert body["available_quantity"] == payload["available_quantity"]


def test_post_products_validation_error(client):
    payload = {
        "name": "test123",
        "category_id": 1,
        "price": 500.0,
        "available_quantity": 7,
    }

    response = client.post("/api/v1/products", json=payload)

    assert response.status_code == 422
    assert "forbidden word" in response.json()["detail"].lower()


def test_put_products_success(client, unique_product_code):
    create_payload = {
        "name": unique_product_code,
        "category_id": 1,
        "price": 500.0,
        "available_quantity": 7,
    }
    create_response = client.post("/api/v1/products", json=create_payload)
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    update_payload = {
        "name": f"{unique_product_code}X",
        "category_id": 2,
        "price": 250.0,
        "available_quantity": 11,
    }

    response = client.put(f"/api/v1/products/{product_id}", json=update_payload)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == product_id
    assert body["name"] == update_payload["name"]
    assert body["category"]["id"] == update_payload["category_id"]
    assert body["price"] == update_payload["price"]
    assert body["available_quantity"] == update_payload["available_quantity"]


def test_get_product_history_records_changes(client, unique_product_code):
    create_payload = {
        "name": unique_product_code,
        "category_id": 1,
        "price": 500.0,
        "available_quantity": 7,
    }
    create_response = client.post("/api/v1/products", json=create_payload)
    assert create_response.status_code == 201
    created = create_response.json()
    product_id = created["id"]

    update_payload = {
        "name": f"{unique_product_code}Y",
        "category_id": 1,
        "price": 600.0,
        "available_quantity": 9,
    }
    update_response = client.put(f"/api/v1/products/{product_id}", json=update_payload)
    assert update_response.status_code == 200

    history_response = client.get(f"/api/v1/products/{product_id}/history")

    assert history_response.status_code == 200
    history = history_response.json()
    assert len(history) >= 2

    latest = history[0]
    previous = history[1]

    assert latest["action"] == "REPLACE"
    assert latest["product_id"] == product_id
    assert latest["previous_state"]["name"] == create_payload["name"]
    assert latest["new_state"]["name"] == update_payload["name"]

    assert previous["action"] == "CREATE"
    assert previous["product_id"] == product_id
    assert previous["previous_state"] is None
    assert previous["new_state"]["name"] == create_payload["name"]
