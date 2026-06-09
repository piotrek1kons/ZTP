from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.REST.data.database import Base, engine
from app.REST.model.product_orm import ProductORM

from ..model.cart_item_orm import CartItemORM
from ..model.cart_orm import CartORM
from ..model.order_item_orm import OrderItemORM
from ..model.order_orm import OrderORM
from ..model.processed_command_orm import ProcessedCommandORM


def create_tables():
    Base.metadata.create_all(engine)


def get_cart_by_user_id(db: Session, user_id: int) -> CartORM | None:
    query = (
        select(CartORM)
        .where(CartORM.user_id == user_id)
        .options(
            selectinload(CartORM.items)
            .joinedload(CartItemORM.product)
            .joinedload(ProductORM.category_entity)
        )
    )
    result = db.execute(query)
    return result.scalars().first()


def create_cart(db: Session, user_id: int) -> CartORM:
    cart = CartORM(user_id=user_id)
    db.add(cart)
    db.flush()
    db.refresh(cart)
    return cart


def get_or_create_cart(db: Session, user_id: int) -> CartORM:
    cart = get_cart_by_user_id(db, user_id)
    if cart is not None:
        return cart
    return create_cart(db, user_id)


def get_cart_item_by_id(db: Session, item_id: int) -> CartItemORM | None:
    query = (
        select(CartItemORM)
        .where(CartItemORM.id == item_id)
        .options(joinedload(CartItemORM.product).joinedload(ProductORM.category_entity))
    )
    result = db.execute(query)
    return result.scalars().first()


def get_cart_item_by_id_for_user(db: Session, item_id: int, user_id: int) -> CartItemORM | None:
    query = (
        select(CartItemORM)
        .join(CartORM, CartItemORM.cart_id == CartORM.id)
        .where(CartItemORM.id == item_id, CartORM.user_id == user_id)
        .options(joinedload(CartItemORM.product).joinedload(ProductORM.category_entity))
    )
    result = db.execute(query)
    return result.scalars().first()


def get_cart_item_by_cart_and_product(db: Session, cart_id: int, product_id: int) -> CartItemORM | None:
    query = select(CartItemORM).where(
        CartItemORM.cart_id == cart_id,
        CartItemORM.product_id == product_id,
    )
    result = db.execute(query)
    return result.scalars().first()


def add_cart_item(db: Session, cart_id: int, product_id: int, quantity: int) -> CartItemORM:
    item = CartItemORM(cart_id=cart_id, product_id=product_id, quantity=quantity)
    db.add(item)
    db.flush()
    db.refresh(item)
    return item


def update_cart_item_quantity(db: Session, item: CartItemORM, quantity: int) -> CartItemORM:
    item.quantity = quantity
    db.add(item)
    db.flush()
    db.refresh(item)
    return item


def delete_cart_item(db: Session, item: CartItemORM):
    db.delete(item)
    db.flush()


def clear_cart_items(db: Session, cart_id: int):
    db.execute(delete(CartItemORM).where(CartItemORM.cart_id == cart_id))


def get_product_for_update(db: Session, product_id: int) -> ProductORM | None:
    query = (
        select(ProductORM)
        .where(ProductORM.id == product_id)
        .with_for_update()
    )
    result = db.execute(query)
    return result.scalars().first()


def create_order(db: Session, user_id: int, total_amount: float, items_count: int) -> OrderORM:
    order = OrderORM(
        user_id=user_id,
        order_number="TEMP",
        status="PENDING",
        items_count=items_count,
        total_amount=total_amount,
    )
    db.add(order)
    db.flush()
    db.refresh(order)
    return order


def update_order_number(db: Session, order: OrderORM, order_number: str) -> OrderORM:
    order.order_number = order_number
    db.add(order)
    db.flush()
    db.refresh(order)
    return order


def add_order_item(
    db: Session,
    order_id: int,
    product_id: int | None,
    product_name: str,
    product_price: float,
    quantity: int,
    line_total: float,
) -> OrderItemORM:
    item = OrderItemORM(
        order_id=order_id,
        product_id=product_id,
        product_name=product_name,
        product_price=product_price,
        quantity=quantity,
        line_total=line_total,
    )
    db.add(item)
    db.flush()
    db.refresh(item)
    return item


def get_order_by_id(db: Session, order_id: int) -> OrderORM | None:
    query = (
        select(OrderORM)
        .where(OrderORM.id == order_id)
        .options(selectinload(OrderORM.items))
    )
    result = db.execute(query)
    return result.scalars().first()


def get_order_by_id_for_user(db: Session, order_id: int, user_id: int) -> OrderORM | None:
    query = (
        select(OrderORM)
        .where(OrderORM.id == order_id, OrderORM.user_id == user_id)
        .options(selectinload(OrderORM.items))
    )
    result = db.execute(query)
    return result.scalars().first()


def get_orders_by_user_id(db: Session, user_id: int) -> list[OrderORM]:
    query = (
        select(OrderORM)
        .where(OrderORM.user_id == user_id)
        .order_by(OrderORM.created_at.desc(), OrderORM.id.desc())
        .options(selectinload(OrderORM.items))
    )
    result = db.execute(query)
    return result.scalars().all()


def is_command_already_processed(
    db: Session,
    command_name: str,
    idempotency_key: str,
) -> bool:
    query = (
        select(ProcessedCommandORM)
        .where(
            ProcessedCommandORM.command_name == command_name,
            ProcessedCommandORM.idempotency_key == idempotency_key,
        )
    )
    result = db.execute(query)
    return result.scalars().first() is not None


def add_processed_command(
    db: Session,
    command_name: str,
    idempotency_key: str,
    user_id: int,
) -> ProcessedCommandORM:
    command = ProcessedCommandORM(
        command_name=command_name,
        idempotency_key=idempotency_key,
        user_id=user_id,
    )
    db.add(command)
    db.flush()
    db.refresh(command)
    return command