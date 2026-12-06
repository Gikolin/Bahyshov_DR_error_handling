"""Структурированные журналы ошибок и маскирование контекста запроса."""

import json
import sys
from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from loguru import logger

from app.config import settings

SENSITIVE_HEADERS = {
    "authorization", "cookie", "set-cookie", "x-api-key", "x-auth-token",
}
SENSITIVE_BODY_FIELDS = {
    "password", "token", "refresh_token", "secret", "old_password", "new_password",
}


def mask_sensitive_data(data: Any, mask: str = "***") -> Any:
    """Маскирует чувствительные поля, включая вложенные списки и словари."""
    if isinstance(data, dict):
        return {
            key: mask if key.lower() in SENSITIVE_BODY_FIELDS
            else mask_sensitive_data(value, mask)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [mask_sensitive_data(value, mask) for value in data]
    return data


def mask_headers(headers: dict[str, str]) -> dict[str, str]:
    return {
        key: "***" if key.lower() in SENSITIVE_HEADERS else value
        for key, value in headers.items()
    }


def setup_logging() -> None:
    logger.remove()
    logger.add(
        sys.stdout,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name} | {message} | {extra}",
        level=settings.log_level,
        colorize=True,
        diagnose=False,
    )
    logger.add(
        settings.log_file,
        rotation=["10 MB", "1 day"],
        retention="7 days",
        compression="gz",
        serialize=True,
        level="ERROR",
        enqueue=True,
        encoding="utf-8",
        diagnose=False,
    )


async def get_request_body(request: Request, max_bytes: int = 2048) -> str:
    """Маскирует JSON до обрезки: сырой фрагмент мог бы раскрыть пароль."""
    try:
        raw_body = await request.body()
    except Exception:
        return "[UNABLE TO READ BODY]"
    if not raw_body:
        return ""
    try:
        data = json.loads(raw_body)
    except (ValueError, UnicodeError):
        return "[NON-JSON BODY OMITTED]"
    sanitized = json.dumps(mask_sensitive_data(data), ensure_ascii=False).encode("utf-8")
    if len(sanitized) > max_bytes:
        prefix = sanitized[:max_bytes].decode("utf-8", errors="replace")
        return f"[TRUNCATED] {prefix}... (total {len(raw_body)} bytes)"
    return sanitized.decode("utf-8")


async def log_error(
    request: Request,
    exc: Exception,
    status_code: int,
    request_id: str | None = None,
) -> None:
    request_id = (
        request_id
        or getattr(request.state, "request_id", None)
        or request.headers.get("X-Request-ID")
        or str(uuid4())
    )
    try:
        query_params = mask_sensitive_data(dict(request.query_params))
        # URL тоже маскируется, чтобы token не остался в строке запроса.
        safe_url = str(request.url.replace_query_params(**query_params))
        context = {
            "method": request.method,
            "path": safe_url,
            "client_host": request.client.host if request.client else None,
            "client_port": request.client.port if request.client else None,
            "query_params": query_params,
            "path_params": mask_sensitive_data(dict(request.path_params)),
            "headers": mask_headers(dict(request.headers)),
            "cookies": {key: "***" for key in request.cookies},
            "body": await get_request_body(request)
            if request.method in {"POST", "PUT", "PATCH"} else None,
            "content_type": request.headers.get("content-type"),
        }
    except Exception:
        context = {"context_error": "Unable to extract request context"}
    logged_exception = exc
    if isinstance(exc, RequestValidationError):
        # str(exc) и traceback иначе повторяют raw input, в том числе пароль.
        safe_errors = [
            {key: error[key] for key in ("loc", "msg", "type")}
            for error in exc.errors()
        ]
        logged_exception = RequestValidationError(safe_errors).with_traceback(exc.__traceback__)
    logger.bind(
        **context,
        request_id=request_id,
        status_code=status_code,
        error_type=type(exc).__name__,
        error_message=str(logged_exception),
    ).opt(exception=logged_exception).error("Request error")


setup_logging()
