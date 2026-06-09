from sqlalchemy.orm import Session
from sqlalchemy import select

from ..data.product_repository import get_product_by_name
from ..model.category_orm import CategoryORM
from ..model.forbidden_word_orm import ForbiddenWordORM


class ValidationError(Exception):
	pass


class ConflictError(Exception):
	pass


class ResourceNotFoundError(Exception):
	pass


def validate_product_name_length(name: str):
	if not (3 <= len(name) <= 20):
		raise ValidationError("Product name must be between 3 and 20 characters long.")


def validate_product_name_alphanumeric(name: str):
	if not name.isalnum():
		raise ValidationError("Product name can contain only letters and digits.")


def validate_product_name_not_forbidden(db: Session, name: str):
	# Reject names that contain forbidden words as a substring (case-insensitive).
	query = select(ForbiddenWordORM.word)
	forbidden_words = db.execute(query).scalars().all()

	name_lower = name.lower()
	for word in forbidden_words:
		if word and word.lower() in name_lower:
			raise ValidationError(f"Product name contains forbidden word: {word}.")


def validate_product_name_unique(db: Session, name: str, current_product_id: int | None = None):
	existing = get_product_by_name(db, name)
	if existing:
		if current_product_id is None or existing.id != current_product_id:
			raise ConflictError("Product name already exists.")


def validate_price_for_category(category: CategoryORM, price: float):
	min_price = category.min_price
	max_price = category.max_price
	if not (min_price <= price <= max_price):
		raise ValidationError(
			f"Price for category {category.name} must be between {min_price} and {max_price}."
		)


def validate_price_for_category_id(db: Session, category_id: int, price: float):
	category = db.get(CategoryORM, category_id)
	if category is None:
		raise ResourceNotFoundError("Product category does not exist.")

	validate_price_for_category(category, price)


def validate_available_quantity_non_negative(available_quantity: int):
	if available_quantity < 0:
		raise ValidationError("Available quantity cannot be negative.")
