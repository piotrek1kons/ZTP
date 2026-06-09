from enum import Enum


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


ALLOWED_STATUS_TRANSITIONS = {
    OrderStatus.PENDING: {
        OrderStatus.COMPLETED,
        OrderStatus.CANCELLED,
    },
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
}


def validate_status_transition(
    current_status: str,
    new_status: str,
) -> None:
    """
    Validates if transition from current_status to new_status is allowed.
    Raises ValueError if transition is not allowed.
    """
    current = OrderStatus(current_status)
    
    allowed = ALLOWED_STATUS_TRANSITIONS.get(current, set())
    if OrderStatus(new_status) not in allowed:
        raise ValueError(
            f"Invalid status transition from {current_status} to {new_status}"
        )
