from pydantic import BaseModel


class Category(BaseModel):
    id: int
    name: str
    min_price: float
    max_price: float

    class Config:
        # Umożliwia Pydanticowi mapowanie danych bezpośrednio z atrybutów obiektów (np. student.name) 
        # zamiast tylko ze słowników (np. student["name"]). Jest to niezbędne, aby model mógł 
        # automatycznie "przepisać" dane z instancji klasy StudentORM na schemat JSON.
        from_attributes = True