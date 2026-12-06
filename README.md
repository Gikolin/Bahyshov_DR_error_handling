# Лабораторная работа: обработка ошибок, валидация и логирование в FastAPI

Проект: `Bahyshov_DR_error_handling`.

## Запуск

Требования: Python 3.14 и uv.

```powershell
uv sync
uv run uvicorn app.main:app --reload --no-access-log
```

Swagger UI: <http://127.0.0.1:8000/docs>.

`--no-access-log` отключает отдельный access log Uvicorn, в котором URL
мог бы выводиться с незамаскированными query-параметрами. Ошибки приложения
записываются централизованно через Loguru.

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

![Задание 1: CustomExceptionA, HTTP 409](docs/screenshots/01-custom-a.png)

![Задание 1: CustomExceptionB, HTTP 404](docs/screenshots/01-custom-b.png)

## Задание 2. Логирование ошибок с Loguru

Добавлены централизованное логирование и обработчик неожиданных исключений.
В консоль выводятся контекст запроса и traceback, в `app.log` записываются
JSON-строки уровня ERROR. Ротация выполняется ежедневно, срок хранения
составляет 7 дней, архивы сжимаются в gzip. Используется очередь записи.
Локальные переменные в traceback не раскрываются (`diagnose=False`).

Контекст содержит ID запроса, метод, URL, адрес и порт клиента, заголовки,
query- и path-параметры, cookies, тип содержимого, тело запроса, статус,
тип и сообщение исключения. Пароли и токены маскируются рекурсивно,
чувствительные заголовки и значения cookies заменяются на `***`.
Query-параметры маскируются также внутри URL.

JSON-тело маскируется **перед** обрезкой до 2048 байт: иначе пароль мог бы
остаться в усечённом фрагменте. Невалидный JSON и другие форматы тела
не записываются в исходном виде. Ограничение относится к журналируемому
представлению, а не к размеру принимаемого HTTP-запроса.

| Запрос | Ожидаемый код | Результат |
| --- | --- | --- |
| `GET /test/boom` | 500 | Единый `ErrorResponse`, traceback и контекст в логе |
| `POST /test/echo` | 200 | Возвращает полученный JSON |
| `POST /test/echo?fail=true` | 409 | Тестовая ошибка, тело с замаскированным паролем в логе |

В методических указаниях успешный echo не вызывает исключение, поэтому
сам по себе не проходит через обработчик ошибок. Для воспроизводимой
проверки маскирования добавлен необязательный параметр `fail=true`.
Без него сохраняется обычное поведение echo.

Проверены ответы 409, 404, 500 и успешный echo. В JSON-журнале подтверждены
traceback, контекст запроса, маскирование пароля, вложенного токена,
Authorization, cookies и token в URL; проверена обрезка длинного тела.

Для удобного просмотра последней реальной записи по маршруту добавлен
`scripts/show_log.py`. Скрипт читает `app.log` и форматирует существующую
запись, не создавая новых событий:

```powershell
uv run python scripts/show_log.py /test/echo
uv run python scripts/show_log.py /test/boom --traceback
```

Альтернативная команда для просмотра последних записей в PowerShell:

```powershell
Get-Content .\app.log -Tail 3 | ForEach-Object {
    $entry = $_ | ConvertFrom-Json
    $entry.record.extra | ConvertTo-Json -Depth 10
}
```

![Задание 2: единый ответ на неожиданную ошибку, HTTP 500](docs/screenshots/02-boom.png)

![Задание 2: реальная запись app.log с замаскированным паролем](docs/screenshots/02-echo-masked.png)

![Задание 2: traceback неожиданного исключения из app.log](docs/screenshots/02-log-traceback.png)

## Задание 3. Валидация данных и RequestValidationError

Добавлена модель `UserCreate` и маршрут `POST /users/register`.
Проверяются следующие ограничения:

| Поле | Ограничение |
| --- | --- |
| `username` | Строка длиной от 3 до 50 символов |
| `age` | Целое число строго больше 18 |
| `email` | Корректный адрес электронной почты (`EmailStr`) |
| `password` | Строка длиной от 8 до 16 символов |
| `phone` | Необязательная строка или `null`, по умолчанию `Unknown` |

Для `EmailStr` через `uv add "pydantic[email]"` добавлен email-validator.
При успехе возвращаются только `username` и `email`. Пароль в ответ не включается.
Это учебная проверка данных: сохранение пользователей в базу в задании не предусмотрено.

Обработчик `RequestValidationError` возвращает HTTP 422 и `ErrorResponse`:
`error_type="ValidationError"`, `message="Request validation failed"`,
список `details` с полями `field`, `message` и `type` для каждой ошибки.
Путь поля включает источник данных, например `body.age`.

Ошибки валидации логируются вместе с замаскированным телом запроса.
Из журналируемого представления исключения удалены исходные значения `input`
и `ctx`: иначе `str(exc)` и traceback могли бы раскрыть пароль повторно.
В ответ клиенту исходные значения тоже не включаются.

Пример корректного запроса для этого этапа:

```json
{
  "username": "alice",
  "age": 25,
  "email": "alice@example.com",
  "password": "securepwd",
  "phone": "+79991234567"
}
```

Пример некорректного запроса:

```json
{
  "username": "a",
  "age": 17,
  "email": "not-email",
  "password": "short"
}
```

Проверены успешная регистрация, отсутствие и `null` для телефона, четыре
одновременные ошибки, граничные длины username/password, возраст 18 и 19,
пропуск обязательного поля, неверная структура тела и повреждённый JSON.
Подтверждена запись ошибок в файл без исходных паролей в сообщениях и traceback.

![Задание 3: успешная регистрация, HTTP 200](docs/screenshots/03-register-ok.png)

![Задание 3: четыре ошибки полей в формате ErrorResponse, HTTP 422](docs/screenshots/03-validation-errors.png)

## Задание 4. Problem Details для HTTP 422

Ответ обработчика валидации переведён на формат
[Problem Details (RFC 9457)](https://www.rfc-editor.org/rfc/rfc9457.html).
Используется `Content-Type: application/problem+json` и поля `type`, `title`,
`status`, `detail`, `instance`. Расширение `errors` содержит массив элементов
`ValidationErrorDetail`: `field`, `message`, `code`.

HTTP-код и значение `status` равны 422. `instance` содержит URL неуспешного
запроса, а `type` использует учебный URI из методических указаний.
Другие ошибки приложения по-прежнему возвращают `ErrorResponse`.
Ответ этапа 3 сохранён в истории Git и на скриншоте выше.

В OpenAPI описаны media type, полная схема и пример ответа 422 для
`POST /users/register`. Общее описание 422 подключено и к остальным маршрутам,
чтобы ошибки параметров тоже соответствовали документации.
Вложенная схема ошибок встроена без неразрешимых локальных `$ref`.

Пример фрагмента ответа:

```json
{
  "type": "https://example.com/problems/validation-error",
  "title": "Validation Error",
  "status": 422,
  "detail": "The request body failed validation.",
  "instance": "http://127.0.0.1:8000/users/register",
  "errors": [
    {
      "field": "body.age",
      "message": "Input should be greater than 18",
      "code": "greater_than"
    }
  ]
}
```

![Задание 4: Problem Details и application/problem+json](docs/screenshots/04-problem-details.png)

![Задание 4: описание и пример HTTP 422 в Swagger UI](docs/screenshots/04-openapi-422.png)

Проверены четыре одновременные ошибки регистрации, валидация path/query,
HTTP-код и Content-Type, прежние ответы 409/404/500 и успешная регистрация.
Схема OpenAPI содержит пример, полную вложенную структуру ошибок и только
`application/problem+json` для 422; все ссылки `$ref` разрешаются.

## Задание 5. Самостоятельная работа

### 5.1. Middleware X-Request-ID

ASGI-middleware генерирует новый UUID для каждого HTTP-запроса, сохраняет его
в `request.state.request_id` и добавляет в ответ заголовок `X-Request-ID`.
Внешний заголовок не подменяет сгенерированный идентификатор.
Тот же UUID используется в контексте Loguru. Для неожиданной ошибки 500
обработчик явно добавляет сохранённый ID, поскольку ответ формируется
внешним `ServerErrorMiddleware`.

### 5.2. Обработчик HTTPException

Зарегистрирован обработчик базового `starlette.exceptions.HTTPException`:
он охватывает и исключения FastAPI, и стандартные 404/405 от маршрутизатора.
Ошибки логируются, возвращается `ErrorResponse` с типом `HTTPException`.
Исходные HTTP-заголовки исключения сохраняются (например,
`WWW-Authenticate` для 401 и `Allow` для 405).

Для демонстрации добавлен `GET /test/http/{status_code}`. Например,
`GET /test/http/403` возвращает HTTP 403 и сообщение `HTTP error 403`.
Параметр ограничен диапазоном 400-599.

### 5.3. Валидация сложных паролей

Добавлен `@field_validator("password")`: пароль должен содержать минимум
одну цифру и один специальный символ; пробел не считается спецсимволом.
Ограничение длины 8-16 символов сохранено. Проверка не требует заглавной
буквы или других условий, отсутствующих в задании.

Актуальный пример корректного запроса (он также установлен в Swagger UI):

```json
{
  "username": "alice",
  "age": 25,
  "email": "alice@example.com",
  "password": "Secure1!",
  "phone": "+79991234567"
}
```

`Secure!!` отклоняется без цифры, `Password1` - без спецсимвола.
`Secure1!` принимается. При отказе возвращается Problem Details (HTTP 422)
с полем `body.password`. Пример `securepwd` из этапа 3 относился к состоянию
до добавления этой проверки и в итоговой версии больше не проходит.
