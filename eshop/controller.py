from fastapi import HTTPException
from sqlalchemy import func, select, update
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
    def find_by_name(db: Session, name: str) -> Product | None:
        """The product with this name, whatever the case (the oldest if several)."""
        return db.scalars(
            select(Product).where(func.lower(Product.name) == name.lower()).order_by(Product.id)
        ).first()

    @staticmethod
    def create_product(db: Session, data: ProductIn) -> tuple[Product, bool]:
        """Create the product, unless one with the same name (whatever the case)
        exists: then only add data.stock to its stock, the other fields are ignored.

        Returns the product and whether it was created.
        """
        product = ProductController.find_by_name(db, data.name)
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
    def buy_product(db: Session, name: str, quantity: int) -> Product:
        """Take quantity items out of the stock of the product with this name
        (whatever the case): 404 if there is none, 409 if fewer than quantity are left."""
        product = ProductController.find_by_name(db, name)
        if product is None:
            raise HTTPException(status_code=404, detail=f"Product {name!r} not found")
        # A single UPDATE that only applies while enough items are left, so two
        # buyers at the same time cannot both get the last ones.
        remaining = db.scalar(
            update(Product)
            .where(Product.id == product.id, Product.stock >= quantity)
            .values(stock=Product.stock - quantity)
            .returning(Product.stock)
        )
        db.commit()
        db.refresh(product)  # the stock as it is now in the database
        if remaining is None:
            raise HTTPException(
                status_code=409,
                detail=f"Not enough {product.name} in stock: {product.stock} left, {quantity} asked",
            )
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
