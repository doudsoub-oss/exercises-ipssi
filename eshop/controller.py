from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from model import Product
from serializer import ProductIn


class ProductController:
    @staticmethod
    def get_products(db: Session) -> list[Product]:
        return list(db.scalars(select(Product)))

    @staticmethod
    def get_product(db: Session, product_id: int) -> Product:
        product = db.get(Product, product_id)
        if product is None:
            raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
        return product

    @staticmethod
    def create_product(db: Session, data: ProductIn) -> Product:
        product = Product(**data.model_dump())
        db.add(product)
        db.commit()
        db.refresh(product)  # load the values the database set: id, created_at
        return product

    @staticmethod
    def update_product(db: Session, product_id: int, data: ProductIn) -> Product:
        product = ProductController.get_product(db, product_id)
        for field, value in data.model_dump().items():
            setattr(product, field, value)
        db.commit()
        db.refresh(product)
        return product

    @staticmethod
    def delete_product(db: Session, product_id: int) -> Product:
        product = ProductController.get_product(db, product_id)
        db.delete(product)
        db.commit()
        return product
