from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status, Header
from sqlalchemy.orm import Session

from app.REST.data.database import get_db
from app.identity.service.auth_exceptions import AuthorizationError
from app.identity.service.auth_service import SESSION_MAX_AGE_SECONDS, get_current_user

from ..model.cart_schema import (
    CartItemCreate,
    CartItemUpdate,
    CartResponse,
    OrderDashboardSummaryResponse,
    OrderListItemResponse,
    OrderResponse,
)
from ..service.cart_query_service import get_order_dashboard_summary
from ..service.cart_service import add_item_to_cart, get_cart, get_order, list_orders, remove_item_from_cart, update_item_quantity
from ..service.cart_validators import ResourceNotFoundError, ValidationError
from ..service.checkout_handler import CheckoutCommand, handle_checkout
from ..service.complete_order_command import CompleteOrderCommand
from ..service.complete_order_handler import handle_complete_order
from ..service.cancel_order_command import CancelOrderCommand
from ..service.cancel_order_handler import handle_cancel_order

router = APIRouter(tags=["Cart and Orders"])


def _get_current_user(
    response: Response,
    auth_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if auth_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Brak aktywnej sesji.")

    try:
        user = get_current_user(db, auth_token)
        response.set_cookie(
            key="auth_token",
            value=auth_token,
            httponly=True,
            samesite="lax",
            secure=False,
            max_age=SESSION_MAX_AGE_SECONDS,
        )
        return user
    except AuthorizationError as ex:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(ex)) from ex


@router.get("/cart", response_model=CartResponse)
def get_cart_endpoint(current_user=Depends(_get_current_user), db: Session = Depends(get_db)):
    return get_cart(db, current_user.id)


@router.post("/cart/items", response_model=CartResponse, status_code=status.HTTP_200_OK)
def add_cart_item_endpoint(
    payload: CartItemCreate,
    current_user=Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return add_item_to_cart(db, current_user.id, payload)
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex)) from ex


@router.patch("/cart/items/{item_id}", response_model=CartResponse)
def update_cart_item_endpoint(
    item_id: int,
    payload: CartItemUpdate,
    current_user=Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return update_item_quantity(db, current_user.id, item_id, payload)
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex)) from ex


@router.delete("/cart/items/{item_id}", response_model=CartResponse)
def delete_cart_item_endpoint(
    item_id: int,
    current_user=Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return remove_item_from_cart(db, current_user.id, item_id)
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex)) from ex


@router.post("/cart/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def checkout_endpoint(current_user=Depends(_get_current_user), db: Session = Depends(get_db)):
    try:
        return handle_checkout(db, CheckoutCommand(user_id=current_user.id))
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex)) from ex


@router.get("/orders", response_model=list[OrderListItemResponse])
def list_orders_endpoint(current_user=Depends(_get_current_user), db: Session = Depends(get_db)):
    return list_orders(db, current_user.id)


@router.get("/orders/dashboard/summary", response_model=OrderDashboardSummaryResponse)
def order_dashboard_summary_endpoint(current_user=Depends(_get_current_user), db: Session = Depends(get_db)):
    return get_order_dashboard_summary(db, current_user.id)


@router.get("/orders/{order_id}", response_model=OrderResponse)
def get_order_endpoint(order_id: int, current_user=Depends(_get_current_user), db: Session = Depends(get_db)):
    order = get_order(db, current_user.id, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order does not exist.")
    return order


@router.post("/orders/{order_id}/complete", response_model=OrderResponse, status_code=status.HTTP_200_OK)
def complete_order_endpoint(
    order_id: int,
    current_user=Depends(_get_current_user),
    db: Session = Depends(get_db),
    idempotency_key: str = Header(...),
):
    try:
        command = CompleteOrderCommand(
            user_id=current_user.id,
            order_id=order_id,
            idempotency_key=idempotency_key,
        )
        return handle_complete_order(db, command)
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex)) from ex
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse, status_code=status.HTTP_200_OK)
def cancel_order_endpoint(
    order_id: int,
    current_user=Depends(_get_current_user),
    db: Session = Depends(get_db),
    idempotency_key: str = Header(...),
):
    try:
        command = CancelOrderCommand(
            user_id=current_user.id,
            order_id=order_id,
            idempotency_key=idempotency_key,
        )
        return handle_cancel_order(db, command)
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ex)) from ex
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex