"""Показать последнюю реальную запись app.log для маршрута без длинной JSON-строки."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="Маршрут, например /test/echo или /test/boom")
    parser.add_argument("--file", default="app.log", help="Путь к журналу")
    parser.add_argument("--traceback", action="store_true", help="Вывести traceback")
    args = parser.parse_args()
    latest = None
    with Path(args.file).open(encoding="utf-8") as source:
        for line in source:
            entry = json.loads(line)
            if urlsplit(entry["record"]["extra"].get("path", "")).path == args.path:
                latest = entry
    if latest is None:
        parser.exit(1, f"No log entry for {args.path}\n")
    context = dict(latest["record"]["extra"])
    body = context.get("body")
    if body:
        try:
            context["body"] = json.loads(body)
        except ValueError:
            pass
    print(f"Log file: {args.file}")
    print(f"Time: {latest['record']['time']['repr']}")
    if args.traceback:
        text = latest["text"]
        start = text.find("Traceback")
        print(text[start:] if start >= 0 else text)
    else:
        print(json.dumps(context, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
