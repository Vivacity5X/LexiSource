"""SQLAlchemy engine and session setup for the local SQLite store."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import DATABASE_PATH, STORAGE_DIR


def make_engine():
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return create_engine(
        f"sqlite:///{DATABASE_PATH.as_posix()}",
        connect_args={"check_same_thread": False},
    )


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


def init_db() -> None:
    from app.models import Base

    Base.metadata.create_all(engine)


def get_session():
    with SessionLocal() as session:
        yield session
