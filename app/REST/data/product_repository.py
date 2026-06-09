from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy import func
from sqlalchemy import desc
from sqlalchemy import text

from ..model.product_orm import ProductORM
from ..model.product_history_orm import ProductHistoryORM
from .database import Base, engine


def create_tables():
    Base.metadata.create_all(engine)

    # Lightweight compatibility migration for existing Lab databases.
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                ALTER TABLE notifications
                ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                """
            )
        )
        connection.execute(
            text(
                """
                ALTER TABLE notifications
                ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(80)
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE notifications
                SET idempotency_key = CONCAT('legacy_notif_', id)
                WHERE idempotency_key IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                ALTER TABLE notifications
                ALTER COLUMN idempotency_key SET NOT NULL
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS uq_notifications_idempotency_key
                ON notifications (idempotency_key)
                """
            )
        )


def get_all_products(db: Session):
    query = (
        select(ProductORM)
        .options(joinedload(ProductORM.category_entity))
    )
    result = db.execute(query)
    return result.scalars().all()


def get_product_by_id(db: Session, product_id: int):
    query = (
        select(ProductORM)
        .where(ProductORM.id == product_id)
        .options(joinedload(ProductORM.category_entity))
    )
    result = db.execute(query)
    return result.scalars().first()


def get_product_by_name(db: Session, product_name: str):
    query = (
        select(ProductORM)
        .where(func.lower(ProductORM.name) == product_name.lower())
        .options(joinedload(ProductORM.category_entity))
    )
    result = db.execute(query)
    return result.scalars().first()


def create_product(
    db: Session,
    name: str,
    category_id: int,
    price: float,
    available_quantity: int,
):
    product = ProductORM(
        name=name,
        category_id=category_id,
        price=price,
        available_quantity=available_quantity,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def update_product(
    db: Session,
    product: ProductORM,
    name: str,
    category_id: int,
    price: float,
    available_quantity: int,
):
    product.name = name
    product.category_id = category_id
    product.price = price
    product.available_quantity = available_quantity
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def delete_product(db: Session, product: ProductORM):
    db.delete(product)
    db.commit()


def serialize_product_state(product: ProductORM):
    return {
        "id": product.id,
        "name": product.name,
        "category_id": product.category_id,
        "price": product.price,
        "available_quantity": product.available_quantity,
    }


def create_product_history_entry(
    db: Session,
    product_id: int,
    action: str,
    previous_state: dict | None,
    new_state: dict | None,
):
    entry = ProductHistoryORM(
        product_id=product_id,
        action=action,
        previous_state=previous_state,
        new_state=new_state,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def get_product_history(db: Session, product_id: int):
    query = (
        select(ProductHistoryORM)
        .where(ProductHistoryORM.product_id == product_id)
        .order_by(desc(ProductHistoryORM.changed_at), desc(ProductHistoryORM.id))
    )
    result = db.execute(query)
    return result.scalars().all()