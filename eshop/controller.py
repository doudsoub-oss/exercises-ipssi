from fastapi import HTTPException
from sqlalchemy import func, select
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
    def create_product(db: Session, data: ProductIn) -> tuple[Product, bool]:
        """Create the product, unless one with the same name (whatever the case)
        exists: then only add data.stock to its stock, the other fields are ignored.

        Returns the product and whether it was created.
        """
        product = db.scalars(
            select(Product).where(func.lower(Product.name) == data.name.lower())
        ).first()
        created = product is None
        if created:
            product = Product(**data.model_dump())
            db.add(product)
        else:
            # Computed by the database (stock = stock + n), so two requests at
            # the same time cannot both start from the same old stock.
            product.stock = Product.stock + data.stock
        db.commit()
        db.refresh(product)  # load the values the database set: id, created_at, stock
        return product, created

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
