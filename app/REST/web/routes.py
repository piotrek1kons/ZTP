from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from ..service.product_service import (
    create_new_product,
    list_product_change_history,
    list_products,
    list_products_by_id,
    patch_existing_product,
    remove_product,
    replace_existing_product,
)
from ..data.database import get_db
from ..model.product_history_schema import ProductHistoryEntry
from ..model.product_schema import Product, ProductCreate, ProductDetails, ProductPatch, ProductUpdate
from ..service.product_validators import ConflictError, ResourceNotFoundError, ValidationError

router = APIRouter(tags=["Products"])

@router.get("/api/v1/products", response_model=list[Product]) #list[ProductORM] -> list[Product] -> json
def get_products(db: Session = Depends(get_db)):
    return list_products(db)

@router.get("/api/v1/products/{id}", response_model=ProductDetails) #ProductORM -> Product -> json
def get_product(id: int, db: Session = Depends(get_db)):
    product = list_products_by_id(db, id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product does not exist.")
    return product


@router.get("/api/v1/products/{id}/history", response_model=list[ProductHistoryEntry])
def get_product_history_endpoint(id: int, db: Session = Depends(get_db)):
    return list_product_change_history(db, id)


@router.post("/api/v1/products", response_model=ProductDetails, status_code=status.HTTP_201_CREATED)
def create_product_endpoint(payload: ProductCreate, db: Session = Depends(get_db)):
    try:
        return create_new_product(db, payload)
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ConflictError as ex:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex)) from ex


@router.put("/api/v1/products/{id}", response_model=ProductDetails)
def replace_product_endpoint(id: int, payload: ProductUpdate, db: Session = Depends(get_db)):
    try:
        product = replace_existing_product(db, id, payload)
        if product is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product does not exist.")
        return product
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ConflictError as ex:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex)) from ex


@router.patch("/api/v1/products/{id}", response_model=ProductDetails)
def patch_product_endpoint(id: int, payload: ProductPatch, db: Session = Depends(get_db)):
    try:
        product = patch_existing_product(db, id, payload)
        if product is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product does not exist.")
        return product
    except ValidationError as ex:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(ex)) from ex
    except ConflictError as ex:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ex)) from ex
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex)) from ex


@router.delete("/api/v1/products/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product_endpoint(id: int, db: Session = Depends(get_db)):
    try:
        removed = remove_product(db, id)
        if removed is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product does not exist.")
    except ResourceNotFoundError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex)) from ex
    return Response(status_code=status.HTTP_204_NO_CONTENT)