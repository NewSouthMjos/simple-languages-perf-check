from sqlalchemy import Column, Integer, MetaData, String, Table, insert
from sqlalchemy.ext.asyncio import AsyncEngine

from app.dto import CreateGoodDTO

metadata = MetaData()

goods = Table(
    "goods",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("title", String(100), nullable=False),
    Column("description", String(500), nullable=False),
    Column("price", Integer, nullable=False),
)


async def insert_good(engine: AsyncEngine, dto: CreateGoodDTO) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            insert(goods).values(
                title=dto.title,
                description=dto.description,
                price=dto.price,
            )
        )
