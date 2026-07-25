import os

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def _async_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url.removeprefix("postgresql://")
    return url


def create_engine() -> AsyncEngine:
    database_url = os.environ["DATABASE_URL"]
    return create_async_engine(
        _async_database_url(database_url),
        pool_size=100,
        max_overflow=0,
        pool_timeout=5,
        pool_pre_ping=False,
        connect_args={"ssl": False},
    )
