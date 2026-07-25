from fastapi import APIRouter, Request, Response

from app.dto import CreateGoodDTO
from app.repository import insert_good

router = APIRouter()


@router.get("/health")
async def health() -> Response:
    return Response(content="OK", media_type="text/plain", status_code=200)


@router.post("/goods", status_code=201)
async def create_good(dto: CreateGoodDTO, request: Request) -> Response:
    await insert_good(request.app.state.engine, dto)
    return Response(content="OK", media_type="text/plain", status_code=201)
