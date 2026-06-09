from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from main import app
from app.REST.data.database import engine, get_db


@pytest.fixture
def db_session():
    connection = engine.connect()
    outer_transaction = connection.begin()
    session = Session(bind=connection)

    nested_transaction = connection.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def restart_nested_transaction(sess, transaction):
        nonlocal nested_transaction
        if outer_transaction.is_active and not nested_transaction.is_active:
            nested_transaction = connection.begin_nested()

    try:
        yield session
    finally:
        session.close()
        outer_transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.state.enable_notifications_worker = False
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)
    app.state.enable_notifications_worker = True


@pytest.fixture
def unique_product_code() -> str:
    # Keep it short, alphanumeric, and free of forbidden substrings.
    return f"P{uuid4().hex[:10]}"
