from datetime import datetime

from pydantic import BaseModel


class ProductState(BaseModel):
    id: int
    name: str
    category_id: int
    price: float
    available_quantity: int


class ProductHistoryEntry(BaseModel):
    id: int
    product_id: int
    action: str
    previous_state: ProductState | None = None
    new_state: ProductState | None = None
    changed_at: datetime

    class Config:
        from_attributes = True