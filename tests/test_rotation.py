"""Проверки настоящих gzip-архивов при ротации по размеру и времени."""

import gzip
import json
from datetime import datetime, timedelta


def archive_entries(log_path):
    entries = []
    for path in log_path.parent.glob("*.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as source:
            entries.extend(json.loads(line) for line in source)
    return entries


def test_log_rotates_at_ten_megabytes(error_log):
    from loguru import logger

    for _ in range(6):
        logger.error("{}", "x" * 1_000_000)
    logger.complete()
    archives = list(error_log.parent.glob("*.gz"))
    assert archives
    contents = []
    for path in archives:
        with gzip.open(path, "rb") as source:
            contents.append(source.read())
    assert any(8_000_000 <= len(content) <= 10_000_000 for content in contents)
    assert error_log.stat().st_size <= 10_000_000
    current = [json.loads(line) for line in error_log.read_text(encoding="utf-8").splitlines()]
    assert len(archive_entries(error_log)) + len(current) == 6


def test_log_rotates_after_one_day(error_log):
    from loguru import logger

    now = datetime.now().astimezone()
    logger.error("before-day")
    logger.patch(lambda record: record.update(time=now + timedelta(hours=23))).error("within-day")
    logger.complete()
    assert not list(error_log.parent.glob("*.gz"))
    logger.patch(lambda record: record.update(time=now + timedelta(hours=25))).error("after-day")
    logger.complete()
    assert {entry["record"]["message"] for entry in archive_entries(error_log)} == {
        "before-day", "within-day",
    }
    assert "after-day" in error_log.read_text(encoding="utf-8")
    assert "before-day" not in error_log.read_text(encoding="utf-8")


def test_size_rotation_does_not_postpone_daily_rotation(error_log):
    from loguru import logger

    now = datetime.now().astimezone()
    logger.error("{}", "x" * 1_000_000)
    at_23h = logger.patch(lambda record: record.update(time=now + timedelta(hours=23)))
    for _ in range(4):
        at_23h.error("{}", "x" * 1_000_000)
    logger.complete()
    assert len(list(error_log.parent.glob("*.gz"))) == 1
    logger.patch(lambda record: record.update(time=now + timedelta(hours=25))).error("after-both")
    logger.complete()
    assert len(list(error_log.parent.glob("*.gz"))) == 2
    assert len(archive_entries(error_log)) == 5
    assert "after-both" in error_log.read_text(encoding="utf-8")
