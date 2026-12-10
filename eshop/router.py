from fastapi import APIRouter, Response

from controller import ProductController
from db import DB
from serializer import ProductIn, ProductOut, PurchaseIn

router = APIRouter()
router.prefix = "/products"

# Plain `def`, not `async def`: SQLAlchemy's session blocks while it waits for
# the database, and FastAPI runs `def` routes in a thread pool so the server
# keeps answering other requests meanwhile.

@router.get("/health")
def health():
    return {"status": "ok"}

@router.get("/", response_model=list[ProductOut])
def get_products(db: DB):
    return ProductController.get_products(db)

@router.post("/new", response_model=ProductOut, status_code=201)
def create_product(product: ProductIn, db: DB, response: Response):
    result, created = ProductController.create_product(db, product)
    if not created:
        response.status_code = 200  # existing product, only its stock went up
    return result

@router.post("/buy", response_model=ProductOut,
             responses={404: {"description": "No product with this name"}, 409: {"description": "Not enough stock"}})
def buy_product(purchase: PurchaseIn, db: DB):
    return ProductController.buy_product(db, purchase.name, purchase.stock)

@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: DB):
    return ProductController.get_product(db, product_id)

@router.put("/{product_id}/update", response_model=ProductOut)
def update_product(product_id: int, product: ProductIn, db: DB):
    return ProductController.update_product(db, product_id, product)

@router.delete("/{product_id}/delete", response_model=ProductOut)
def delete_product(product_id: int, db: DB):
    return ProductController.delete_product(db, product_id)
