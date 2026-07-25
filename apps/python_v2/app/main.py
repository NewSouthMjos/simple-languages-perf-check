from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import msgspec
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from app.db import INSERT_GOOD, create_pool
from app.dto import CreateGoodDTO

_HEALTH = Response(content=b"OK", media_type="text/plain", status_code=200)
_CREATED = Response(content=b"OK", media_type="text/plain", status_code=201)
_BAD = Response(content=b"Bad Request", media_type="text/plain", status_code=400)
_DECODER = msgspec.json.Decoder(CreateGoodDTO)


async def health(_: Request) -> Response:
    return _HEALTH


async def create_good(request: Request) -> Response:
    try:
        dto = _DECODER.decode(await request.body())
    except (msgspec.DecodeError, msgspec.ValidationError):
        return _BAD

    async with request.app.state.pool.acquire() as conn:
        await conn.execute(INSERT_GOOD, dto.title, dto.description, dto.price)
    return _CREATED


@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[None]:
    pool = await create_pool()
    app.state.pool = pool
    try:
        yield
    finally:
        await pool.close()


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/goods", create_good, methods=["POST"]),
    ],
    lifespan=lifespan,
)
