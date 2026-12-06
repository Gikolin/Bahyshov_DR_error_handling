# Лабораторная работа: обработка ошибок, валидация и логирование в FastAPI

Проект: `Bahyshov_DR_error_handling`.

## Запуск

Требования: Python 3.14 и uv.

```powershell
uv sync
uv run uvicorn app.main:app --reload
```

Swagger UI: <http://127.0.0.1:8000/docs>.

## Задание 0. Подготовка проекта

Инициализирован проект uv, создано виртуальное окружение и установлены
`fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `loguru` через `uv add`.
Версии зависимостей зафиксированы в `uv.lock`.

Создана структура `app/` из методических указаний, определён класс настроек
и подключены заготовки роутеров. Экземпляр `settings` и объекты роутеров
созданы сразу, чтобы начальное приложение запускалось.

Проверка: `GET /` возвращает HTTP 200 и
`{"message": "Hello, Error Handling Lab!"}`; `/docs` и `/openapi.json` доступны.

На рисунке показаны выполненный запрос `GET /` и ответ сервера с кодом 200.

![Задание 0: успешный запуск приложения и ответ GET /](docs/screenshots/00-start.png)

## Задание 1. Пользовательские исключения и обработчики

Созданы классы `CustomExceptionA` и `CustomExceptionB`. Каждый хранит сообщение
и HTTP-статус. В `app/handlers.py` реализованы и зарегистрированы в приложении
отдельные обработчики. Ответы соответствуют общей модели `ErrorResponse`:
`status_code`, `error_type`, `message`, `details`.

| Запрос | Ожидаемый код | Результат |
| --- | --- | --- |
| `GET /test/a/-5` | 409 | `CustomAError`, отрицательное значение запрещено |
| `GET /test/b/200` | 404 | `CustomBError`, объект 200 не найден |
| `GET /test/a/0` | 200 | `OK, value=0` |
| `GET /test/b/100` | 200 | `Item 100 exists` |

Проверены ошибочные запросы и граничные допустимые значения. Форматы ошибок
также описаны в OpenAPI, чтобы Swagger UI показывал модель ответа.

Пример ответа `GET /test/a/-5`:

```json
{
  "status_code": 409,
  "error_type": "CustomAError",
  "message": "Value cannot be negative (CustomA)",
  "details": null
}
```

Скриншоты для этого этапа пока ожидаются:
`docs/screenshots/01-custom-a.png` и `docs/screenshots/01-custom-b.png`.
