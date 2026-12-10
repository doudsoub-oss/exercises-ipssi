"""Database setup: one SQLite file, one session per request.

    # model.py
    from sqlalchemy.orm import Mapped, mapped_column
    from db import Base

    class Product(Base):
        __tablename__ = "products"
        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str]

    # router.py
    from db import DB

    @router.get("/products")
    def list_products(db: DB):
        return db.scalars(select(Product)).all()
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DB_PATH = Path(__file__).with_name("eshop.db")

# check_same_thread=False: FastAPI runs routes in a thread pool, so a
# connection may be used by a thread other than the one that opened it.
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


@event.listens_for(engine, "connect")
def _enable_foreign_keys(connection, _record):
    # SQLite ignores ForeignKey constraints unless this is turned on per connection.
    connection.execute("PRAGMA foreign_keys = ON")


class Base(DeclarativeBase):
    """Parent class of every model in model.py."""


def init_db() -> None:
    """Create the tables of every model that does not exist yet in the database."""
    import model  # noqa: F401  (registers the models on Base.metadata)

    Base.metadata.create_all(engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: a session for the request, closed after it.

    Changes are only saved by an explicit db.commit(); anything left
    uncommitted is rolled back when the session closes.
    """
    with SessionLocal() as session:
        yield session


# Shortcut for route parameters: `def route(db: DB)`.
DB = Annotated[Session, Depends(get_db)]


if __name__ == "__main__":
    # Run as a script, this file is the module __main__, and model.py's
    # `from db import Base` loads it a second time as `db`, with its own Base.
    # Go through that `db` module so init_db() sees the Base the models use.
    import db

    db.init_db()
    print(f"Database ready: {db.DB_PATH}")
