from sqlalchemy.orm import Session
from ..data.product_repository import (
    create_product,
    create_product_history_entry,
    delete_product,
    get_all_products,
    get_product_history,
    get_product_by_id,
    serialize_product_state,
    update_product,
)
from ..model.product_schema import ProductCreate, ProductPatch, ProductUpdate
from .product_validators import (
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
    validate_available_quantity_non_negative,
    validate_product_name_not_forbidden,
    validate_price_for_category_id,
    validate_product_name_alphanumeric,
    validate_product_name_length,
    validate_product_name_unique,
)


def list_products(db: Session):
    return get_all_products(db)

def list_products_by_id(db: Session, product_id: int):
    return get_product_by_id(db, product_id)


def list_product_change_history(db: Session, product_id: int):
    return get_product_history(db, product_id)


def create_new_product(db: Session, payload: ProductCreate):
    validate_product_name_length(payload.name)
    validate_product_name_alphanumeric(payload.name)
    validate_product_name_not_forbidden(db, payload.name)
    validate_product_name_unique(db, payload.name)
    validate_price_for_category_id(db, payload.category_id, payload.price)
    validate_available_quantity_non_negative(payload.available_quantity)

    created = create_product(
        db,
        name=payload.name,
        category_id=payload.category_id,
        price=payload.price,
        available_quantity=payload.available_quantity,
    )
    create_product_history_entry(
        db,
        product_id=created.id,
        action="CREATE",
        previous_state=None,
        new_state=serialize_product_state(created),
    )
    return created


def replace_existing_product(db: Session, product_id: int, payload: ProductUpdate):
    existing = get_product_by_id(db, product_id)
    if existing is None:
        return None

    previous_state = serialize_product_state(existing)

    validate_product_name_length(payload.name)
    validate_product_name_alphanumeric(payload.name)
    validate_product_name_not_forbidden(db, payload.name)
    validate_product_name_unique(db, payload.name, current_product_id=product_id)
    validate_price_for_category_id(db, payload.category_id, payload.price)
    validate_available_quantity_non_negative(payload.available_quantity)

    updated = update_product(
        db,
        product=existing,
        name=payload.name,
        category_id=payload.category_id,
        price=payload.price,
        available_quantity=payload.available_quantity,
    )
    create_product_history_entry(
        db,
        product_id=updated.id,
        action="REPLACE",
        previous_state=previous_state,
        new_state=serialize_product_state(updated),
    )
    return updated


def patch_existing_product(db: Session, product_id: int, payload: ProductPatch):
    existing = get_product_by_id(db, product_id)
    if existing is None:
        return None

    data = payload.model_dump(exclude_unset=True)
    if not data:
        return existing

    previous_state = serialize_product_state(existing)

    new_name = data.get("name", existing.name)
    new_category_id = data.get("category_id", existing.category_id)
    new_price = data.get("price", existing.price)
    new_quantity = data.get("available_quantity", existing.available_quantity)

    if "name" in data:
        validate_product_name_length(new_name)
        validate_product_name_alphanumeric(new_name)
        validate_product_name_not_forbidden(db, new_name)
        validate_product_name_unique(db, new_name, current_product_id=product_id)

    if "price" in data or "category_id" in data:
        validate_price_for_category_id(db, new_category_id, new_price)

    if "available_quantity" in data:
        validate_available_quantity_non_negative(new_quantity)

    updated = update_product(
        db,
        product=existing,
        name=new_name,
        category_id=new_category_id,
        price=new_price,
        available_quantity=new_quantity,
    )
    create_product_history_entry(
        db,
        product_id=updated.id,
        action="PATCH",
        previous_state=previous_state,
        new_state=serialize_product_state(updated),
    )
    return updated


def remove_product(db: Session, product_id: int):
    existing = get_product_by_id(db, product_id)
    if existing is None:
        return None

    previous_state = serialize_product_state(existing)
    delete_product(db, existing)
    create_product_history_entry(
        db,
        product_id=product_id,
        action="DELETE",
        previous_state=previous_state,
        new_state=None,
    )
    return True