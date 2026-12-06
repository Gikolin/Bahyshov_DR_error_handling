"""Маршруты для проверки обработки ошибок."""

from fastapi import APIRouter

from app.exceptions import CustomExceptionA, CustomExceptionB
from app.schemas import ErrorResponse

router = APIRouter(prefix="/test", tags=["error tests"])


@router.get("/a/{value}", responses={409: {"model": ErrorResponse}})
async def trigger_a(value: int):
    if value < 0:
        raise CustomExceptionA("Value cannot be negative (CustomA)")
    return {"message": f"OK, value={value}"}


@router.get("/b/{item_id}", responses={404: {"model": ErrorResponse}})
async def trigger_b(item_id: int):
    if item_id > 100:
        raise CustomExceptionB(f"Item {item_id} not found")
    return {"message": f"Item {item_id} exists"}
