from .category_schema import Category
from pydantic import BaseModel


class Product(BaseModel):
    id: int
    name: str
    category: Category
    price: float
    available_quantity: int

    class Config:
        # Umożliwia Pydanticowi mapowanie danych bezpośrednio z atrybutów obiektów (np. student.name) 
        # zamiast tylko ze słowników (np. student["name"]). Jest to niezbędne, aby model mógł 
        # automatycznie "przepisać" dane z instancji klasy StudentORM na schemat JSON.
        from_attributes = True


class ProductDetails(Product):
    available_quantity: int


class ProductCreate(BaseModel):
    name: str
    category_id: int
    price: float
    available_quantity: int


class ProductUpdate(BaseModel):
    name: str
    category_id: int
    price: float
    available_quantity: int


class ProductPatch(BaseModel):
    name: str | None = None
    category_id: int | None = None
    price: float | None = None
    available_quantity: int | None = None