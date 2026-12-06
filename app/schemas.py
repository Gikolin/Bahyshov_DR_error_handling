"""Модели запросов и ответов."""

from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ErrorResponse(BaseModel):
    status_code: int
    error_type: str
    message: str
    details: Any | None = None


class ValidationErrorDetail(BaseModel):
    field: str
    message: str
    code: str


class ProblemDetails(BaseModel):
    type: str = "https://example.com/problems/validation-error"
    title: str = "Validation Error"
    status: int = 422
    detail: str = "The request body failed validation."
    instance: str
    errors: list[ValidationErrorDetail] | None = None


def validation_error_response() -> dict[str, Any]:
    """Описание 422 с inline-схемой, пригодной для встраивания в OpenAPI."""
    schema = ProblemDetails.model_json_schema()
    # Локальный #/$defs/... при встраивании иначе указывал бы в корень OpenAPI.
    definitions = schema.pop("$defs")
    schema["properties"]["errors"]["anyOf"][0]["items"] = definitions["ValidationErrorDetail"]
    return {
        "description": "Validation Error",
        "content": {
            "application/problem+json": {
                "schema": schema,
                "example": {
                    "type": "https://example.com/problems/validation-error",
                    "title": "Validation Error",
                    "status": 422,
                    "detail": "The request body failed validation.",
                    "instance": "http://127.0.0.1:8000/users/register",
                    "errors": [
                        {
                            "field": "body.age",
                            "message": "Input should be greater than 18",
                            "code": "greater_than",
                        },
                        {
                            "field": "body.email",
                            "message": "value is not a valid email address: An email address must have an @-sign.",
                            "code": "value_error",
                        },
                    ],
                },
            }
        },
    }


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
                "password": "Secure1!",
                "phone": "+79991234567",
            }
        }
    )

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not any(char.isdigit() for char in value):
            raise ValueError("Password must contain at least one digit")
        if not any(not char.isalnum() and not char.isspace() for char in value):
            raise ValueError("Password must contain at least one special character")
        return value
