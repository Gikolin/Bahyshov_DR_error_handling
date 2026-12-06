"""Пользовательские исключения приложения."""


class CustomExceptionA(Exception):
    """Ошибка конфликта данных, по умолчанию HTTP 409."""

    def __init__(self, message: str = "Custom A error", status_code: int = 409):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class CustomExceptionB(Exception):
    """Ошибка отсутствующего ресурса, по умолчанию HTTP 404."""

    def __init__(self, message: str = "Custom B error", status_code: int = 404):
        self.message = message
        self.status_code = status_code
        super().__init__(message)
