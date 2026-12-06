"""Изолированный журнал для каждого теста и реальное ASGI-приложение."""

import pytest
from fastapi.testclient import TestClient


def pytest_configure(config):
    (config.rootpath / "tmp").mkdir(exist_ok=True)


@pytest.fixture
def error_log(tmp_path, monkeypatch):
    from app.config import settings

    log_path = tmp_path / "errors.log"
    monkeypatch.setattr(settings, "log_file", str(log_path))

    from app.logging_config import logger, setup_logging

    setup_logging()
    try:
        yield log_path
    finally:
        logger.complete()
        logger.remove()


@pytest.fixture
def client(error_log):
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
