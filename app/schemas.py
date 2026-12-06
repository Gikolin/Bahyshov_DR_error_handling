"""Модели запросов и ответов."""

from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ErrorResponse(BaseModel):
    status_code: int
    error_type: str
    message: str
    details: Any | None = None


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    age: int = Field(..., gt=18)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=16)
    phone: str | None = "Unknown"

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "username": "alice",
                "age": 25,
                "email": "alice@example.com",
                "password": "securepwd",
                "phone": "+79991234567",
            }
        }
    )
