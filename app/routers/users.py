"""Маршруты пользователей."""

from fastapi import APIRouter

from app.schemas import ErrorResponse, UserCreate

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/register", responses={422: {"model": ErrorResponse}})
async def register(user: UserCreate):
    """Проверяет входные данные и возвращает публичные поля пользователя."""
    return {"username": user.username, "email": user.email}
