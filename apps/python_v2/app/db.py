import os

import asyncpg

INSERT_GOOD = "INSERT INTO goods (title, description, price) VALUES ($1, $2, $3)"


def _database_url() -> str:
    return os.environ["DATABASE_URL"]


async def create_pool() -> asyncpg.Pool:
    return await asyncpg.create_pool(
        dsn=_database_url(),
        min_size=100,
        max_size=100,
        timeout=5,
        max_inactive_connection_lifetime=0,
        statement_cache_size=1024,
    )
