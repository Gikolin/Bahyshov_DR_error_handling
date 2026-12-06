"""Проверки HTTP-контракта, содержимого журналов и документации."""

import json
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest

VALID_USER = {
    "username": "alice",
    "age": 25,
    "email": "alice@example.com",
    "password": "Secure1!",
}


def read_log(path):
    from loguru import logger

    logger.complete()
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize(
    "path,status,error_type,message",
    [
        ("/test/a/-5", 409, "CustomAError", "Value cannot be negative (CustomA)"),
        ("/test/b/200", 404, "CustomBError", "Item 200 not found"),
    ],
)
def test_custom_errors(client, path, status, error_type, message):
    response = client.get(path)
    assert response.status_code == status
    assert response.json() == {
        "status_code": status, "error_type": error_type,
        "message": message, "details": None,
    }


def test_unexpected_error_is_generic(client, error_log):
    response = client.get("/test/boom")
    assert response.status_code == 500
    assert response.json() == {
        "status_code": 500, "error_type": "InternalServerError",
        "message": "Internal Server Error", "details": None,
    }
    entry = read_log(error_log)[-1]
    assert "Unexpected internal error" in entry["text"]
    assert "Traceback" in entry["text"]
    assert "Unexpected internal error" not in response.text
    assert entry["record"]["extra"]["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize(
    "path,status,header,value",
    [
        ("/test/http/403", 403, None, None),
        ("/test/http/401", 401, "WWW-Authenticate", "Bearer"),
        ("/missing-route", 404, None, None),
        ("/users/register", 405, "Allow", "POST"),
    ],
)
def test_http_exception_and_framework_errors(client, path, status, header, value):
    response = client.get(path)
    assert response.status_code == status
    assert response.json()["error_type"] == "HTTPException"
    assert response.json()["status_code"] == status
    if header:
        assert response.headers[header] == value


def test_validation_returns_all_errors_as_problem_details(client):
    response = client.post("/users/register", json={
        "username": "a", "age": 17, "email": "not-email", "password": "short",
    })
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert set(body) == {"type", "title", "status", "detail", "instance", "errors"}
    assert body["status"] == 422
    assert body["type"] == "https://example.com/problems/validation-error"
    assert body["instance"].endswith("/users/register")
    assert {error["field"] for error in body["errors"]} == {
        "body.username", "body.age", "body.email", "body.password",
    }
    assert all(set(error) == {"field", "message", "code"} for error in body["errors"])


def test_registration_returns_only_public_fields(client):
    response = client.post("/users/register", json=VALID_USER)
    assert response.status_code == 200
    assert response.json() == {"username": "alice", "email": "alice@example.com"}


@pytest.mark.parametrize("password,status", [
    ("Secure1!", 200), ("Secure!!", 422), ("Password1", 422),
    ("Password1 ", 422), ("Abc1!", 422),
    ("A1!" + "x" * 13, 200), ("A1!" + "x" * 14, 422),
])
def test_password_requirements(client, password, status):
    response = client.post("/users/register", json={**VALID_USER, "password": password})
    assert response.status_code == status
    if status == 422:
        assert response.json()["errors"][0]["field"] == "body.password"


@pytest.mark.parametrize("field,value,status", [
    ("age", 18, 422), ("age", 19, 200),
    ("username", "ab", 422), ("username", "abc", 200),
    ("username", "x" * 50, 200), ("username", "x" * 51, 422),
])
def test_user_field_boundaries(client, field, value, status):
    response = client.post("/users/register", json={**VALID_USER, field: value})
    assert response.status_code == status


@pytest.mark.parametrize("path,method,payload,status,error_type", [
    ("/test/a/-5", "GET", None, 409, "CustomExceptionA"),
    ("/test/b/200", "GET", None, 404, "CustomExceptionB"),
    ("/test/boom", "GET", None, 500, "RuntimeError"),
    ("/users/register", "POST", {}, 422, "RequestValidationError"),
    ("/test/http/403", "GET", None, 403, "HTTPException"),
])
def test_errors_reach_json_log(client, error_log, path, method, payload, status, error_type):
    response = client.request(method, path, json=payload)
    assert response.status_code == status
    entries = read_log(error_log)
    assert len(entries) == 1
    extra = entries[0]["record"]["extra"]
    assert extra["status_code"] == status
    assert extra["error_type"] == error_type
    assert extra["request_id"] == response.headers["X-Request-ID"]
    assert extra["method"] == method
    assert extra["path"].endswith(path)
    assert extra["client_host"]
    assert entries[0]["record"]["exception"]["traceback"]


def test_sensitive_request_context_is_masked(client, error_log):
    secrets = ["body-value-923", "nested-value-923", "query-value-923",
               "header-value-923", "cookie-value-923"]
    response = client.post(
        "/test/echo?fail=true&token=" + secrets[2],
        json={"password": secrets[0], "nested": [[{"TOKEN": secrets[1]}]], "data": "visible"},
        headers={"Authorization": secrets[3], "Cookie": "session=" + secrets[4]},
    )
    assert response.status_code == 409
    entry = read_log(error_log)[-1]
    serialized = json.dumps(entry)
    assert all(secret not in serialized for secret in secrets)
    extra = entry["record"]["extra"]
    assert json.loads(extra["body"]) == {
        "password": "***", "nested": [[{"TOKEN": "***"}]], "data": "visible",
    }
    assert extra["headers"]["authorization"] == "***"
    assert extra["cookies"]["session"] == "***"
    assert extra["query_params"]["token"] == "***"


@pytest.mark.parametrize("payload,raw,secret", [
    ({**VALID_USER, "password": "LEAK!"}, False, "LEAK!"),
    ([{"password": "root-secret-923"}], False, "root-secret-923"),
    ('{"password":"broken-secret-923",', True, "broken-secret-923"),
])
def test_validation_does_not_repeat_raw_input(client, error_log, payload, raw, secret):
    if raw:
        response = client.post("/users/register", content=payload, headers={"Content-Type": "application/json"})
    else:
        response = client.post("/users/register", json=payload)
    assert response.status_code == 422
    assert secret not in response.text
    entries = read_log(error_log)
    assert secret not in json.dumps(entries)


def test_long_body_is_masked_before_truncation(client, error_log):
    client.post("/test/echo?fail=true", json={"password": "long-secret-923", "data": "x" * 3000})
    entry = read_log(error_log)[-1]
    assert "long-secret-923" not in json.dumps(entry)
    assert entry["record"]["extra"]["body"].startswith("[TRUNCATED]")
    assert len(entry["record"]["extra"]["body"].encode()) < 2200


def test_request_id_is_unique_and_generated_by_server(client):
    first = client.get("/", headers={"X-Request-ID": "external-id"})
    second = client.get("/", headers={"X-Request-ID": "external-id"})
    first_id, second_id = first.headers["X-Request-ID"], second.headers["X-Request-ID"]
    assert UUID(first_id).version == UUID(second_id).version == 4
    assert first_id != second_id


def test_parallel_requests_keep_their_own_log_ids(client, error_log):
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: client.get("/test/a/-5"), range(8)))
    ids = {response.headers["X-Request-ID"] for response in responses}
    assert len(ids) == 8
    assert all(response.status_code == 409 for response in responses)
    assert {entry["record"]["extra"]["request_id"] for entry in read_log(error_log)} == ids


def test_openapi_documents_problem_details_without_broken_refs(client):
    from app.schemas import ProblemDetails

    schema = client.get("/openapi.json").json()
    for path, method in [("/users/register", "post"), ("/test/a/{value}", "get")]:
        content = schema["paths"][path][method]["responses"]["422"]["content"]
        assert set(content) == {"application/problem+json"}
        problem = content["application/problem+json"]
        assert ProblemDetails.model_validate(problem["example"]).status == 422
        assert problem["schema"]["properties"]["errors"]["anyOf"][0]["items"]["properties"]["code"]

    def check_refs(node):
        if isinstance(node, dict):
            if "$ref" in node:
                reference = node["$ref"]
                assert reference.startswith("#/")
                target = schema
                for part in reference[2:].split("/"):
                    target = target[part.replace("~1", "/").replace("~0", "~")]
            for value in node.values():
                check_refs(value)
        elif isinstance(node, list):
            for value in node:
                check_refs(value)

    check_refs(schema)
