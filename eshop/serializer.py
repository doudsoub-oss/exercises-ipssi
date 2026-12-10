"""Pydantic models: the shape of the JSON the API accepts and returns."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

from model import Category

# Exact Decimal in Python, plain number in JSON (Pydantic would send "19.99" as a string).
Price = Annotated[
    Decimal,
    Field(ge=0, max_digits=10, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]


class ProductIn(BaseModel):
    """Body of POST /products/new and PUT /products/{id}/update."""

    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    price: Price
    stock: int = Field(default=0, ge=0)
    category: Category


class PurchaseIn(BaseModel):
    """Body of POST /products/buy: the product's name (any case) and the number of items bought."""

    name: str = Field(min_length=1)
    stock: int = Field(gt=0)


class ProductOut(ProductIn):
    """A product as the API returns it: the input fields plus those the database sets."""

    model_config = ConfigDict(from_attributes=True)  # lets it be built from a model.Product

    id: int
    created_at: datetime
