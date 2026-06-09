class ValidationError(Exception):
    pass


class ConflictError(Exception):
    pass


class ResourceNotFoundError(Exception):
    pass


def validate_positive_quantity(quantity: int):
    if quantity <= 0:
        raise ValidationError("Quantity must be a positive integer.")


def validate_requested_quantity_available(available_quantity: int, requested_quantity: int):
    if requested_quantity > available_quantity:
        raise ValidationError("Requested quantity exceeds available stock.")


def validate_cart_not_empty(items_count: int):
    if items_count == 0:
        raise ValidationError("Cart cannot be checked out when it is empty.")