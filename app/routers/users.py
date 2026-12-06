"""Маршруты пользователей."""

from fastapi import APIRouter

router = APIRouter(prefix="/users", tags=["users"])
