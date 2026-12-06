"""Маршруты для проверки обработки ошибок."""

from typing import Any

from fastapi import APIRouter, Body, HTTPException, Path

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


@router.get("/boom", responses={500: {"model": ErrorResponse}})
async def boom():
    raise RuntimeError("Unexpected internal error")


@router.get(
    "/http/{status_code}",
    status_code=400,
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 429)},
)
async def trigger_http(status_code: int = Path(..., ge=400, le=599)):
    """Вызывает стандартное HTTPException с указанным кодом ошибки."""
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    raise HTTPException(status_code, detail=f"HTTP error {status_code}", headers=headers)


@router.post("/echo", responses={409: {"model": ErrorResponse}})
async def echo(
    payload: Any = Body(..., examples=[{"password": "secret", "data": "test"}]),
    fail: bool = False,
):
    """Возвращает JSON; fail=true вызывает ошибку для проверки маскирования."""
    if fail:
        raise CustomExceptionA("Echo error for logging demonstration")
    return payload
