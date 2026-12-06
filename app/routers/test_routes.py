"""Маршруты для проверки обработки ошибок."""

from fastapi import APIRouter

router = APIRouter(prefix="/test", tags=["error tests"])
