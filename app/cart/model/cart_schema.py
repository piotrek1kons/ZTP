from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.REST.model.category_schema import Category


class CartItemProductResponse(BaseModel):
    id: int
    name: str
    category: Category
    price: float
    available_quantity: int

    model_config = ConfigDict(from_attributes=True)


class CartItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0, strict=True)


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., gt=0, strict=True)


class CartItemResponse(BaseModel):
    id: int
    product: CartItemProductResponse
    quantity: int
    line_total: float


class CartResponse(BaseModel):
    id: int
    user_id: int
    items: list[CartItemResponse]
    items_count: int
    total_amount: float
    created_at: datetime
    updated_at: datetime


class OrderItemResponse(BaseModel):
    id: int
    product_id: int | None
    product_name: str
    product_price: float
    quantity: int
    line_total: float


class OrderListItemResponse(BaseModel):
    id: int
    order_number: str
    status: str
    items_count: int
    total_amount: float
    created_at: datetime


class OrderDashboardSummaryResponse(BaseModel):
    total_orders: int
    pending_orders: int
    completed_orders: int
    last_order: OrderListItemResponse | None


class OrderResponse(BaseModel):
    id: int
    user_id: int
    order_number: str
    status: str
    items_count: int
    total_amount: float
    items: list[OrderItemResponse]
    created_at: datetime