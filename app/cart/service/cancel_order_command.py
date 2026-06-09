class CancelOrderCommand:
    command_name = "CancelOrderCommand"

    def __init__(
        self,
        user_id: int,
        order_id: int,
        idempotency_key: str,
        source: str = "API",
        reason: str | None = None,
    ):
        self.user_id = user_id
        self.order_id = order_id
        self.idempotency_key = idempotency_key
        self.source = source
        self.reason = reason
