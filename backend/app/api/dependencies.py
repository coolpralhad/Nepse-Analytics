"""FastAPI dependencies shared by API routes."""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.db.session import SessionLocal


def get_db() -> Iterator[Session]:
    """Provide a request-scoped synchronous SQLAlchemy session."""
    with SessionLocal() as session:
        yield session
