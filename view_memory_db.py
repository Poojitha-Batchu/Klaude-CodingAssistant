"""Read-only viewer for the LangGraph SQLite memory/checkpoint database.

Run from the capstone project directory with:
    python view_memory_db.py

Use --db to inspect another database, --thread-id to filter a session, and
--output to choose where the text report is written.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any


DEFAULT_DB_PATH = Path(__file__).resolve().parent / ".klaude" / "memory" / "memory.db"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "memory_db_dump.txt"


def _positive_int(value: str) -> int:
    limit = int(value)
    if limit < 1:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return limit


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, bytes):
        try:
            text = value.decode("utf-8")
        except UnicodeDecodeError:
            return f"<{len(value)} binary bytes>"
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump(mode="json"))
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return repr(value)


def _decode_typed_value(row: dict[str, Any], column: str) -> None:
    data = row.get(column)
    serialization_type = row.get("type")
    if not isinstance(data, bytes) or not isinstance(serialization_type, str):
        return

    try:
        from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
    except ImportError as exc:
        row[f"{column}_decoded"] = f"Cannot decode: LangGraph serializer unavailable ({exc})"
        return

    try:
        decoded = JsonPlusSerializer().loads_typed((serialization_type, data))
    except Exception as exc:
        row[f"{column}_decoded"] = f"Decode failed: {type(exc).__name__}: {exc}"
        return

    row[f"{column}_decoded"] = _jsonable(decoded)


def _display_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return f"<{len(value)} binary bytes>"
    return _jsonable(value)


def inspect_database(
    db_path: Path,
    output_path: Path,
    thread_id: str | None,
    limit: int,
) -> int:
    if not db_path.is_file():
        print(f"Database file not found: {db_path}", file=sys.stderr)
        return 1
    if db_path.resolve() == output_path.resolve():
        print("The report output path must not be the database file.", file=sys.stderr)
        return 1

    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        print(f"Could not open database: {exc}", file=sys.stderr)
        return 1

    report_lines: list[str] = []
    try:
        tables = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        if not tables:
            report_lines.append(
                f"No tables found in {db_path}. "
                "The database is empty or not initialized yet."
            )
        else:
            report_lines.append(f"Database: {db_path}")

            for table in tables:
                escaped_table = table.replace('"', '""')
                columns = connection.execute(
                    f'PRAGMA table_info("{escaped_table}")'
                ).fetchall()
                column_names = [column[1] for column in columns]
                query = f'SELECT * FROM "{escaped_table}"'
                parameters: tuple[str, ...] = ()
                if thread_id is not None and "thread_id" in column_names:
                    query += ' WHERE "thread_id" = ?'
                    parameters = (thread_id,)
                query += f" LIMIT {limit}"

                rows = connection.execute(query, parameters).fetchall()
                report_lines.append(
                    f"\nTable: {table} ({len(rows)} row(s) shown)"
                )
                if not rows:
                    report_lines.append("  No matching rows.")
                    continue

                for row in rows:
                    item = {
                        column_names[index]: row[index]
                        for index in range(len(column_names))
                    }
                    _decode_typed_value(item, "checkpoint")
                    _decode_typed_value(item, "value")
                    item = {
                        key: _display_value(value) for key, value in item.items()
                    }
                    report_lines.append(
                        json.dumps(item, indent=2, ensure_ascii=False, default=repr)
                    )
    except sqlite3.Error as exc:
        print(f"Could not read database: {exc}", file=sys.stderr)
        return 1
    finally:
        connection.close()

    report = "\n".join(report_lines) + "\n"
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
    except OSError as exc:
        print(f"Could not write report to {output_path}: {exc}", file=sys.stderr)
        return 1

    print(report, end="")
    print(f"\nReport saved to: {output_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Display LangGraph checkpoint records from a SQLite database."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Database path (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Text report path (default: {DEFAULT_OUTPUT_PATH})",
    )
    parser.add_argument(
        "--thread-id",
        help="Show rows for only this conversation/session ID where supported.",
    )
    parser.add_argument(
        "--limit",
        type=_positive_int,
        default=50,
        help="Maximum rows to show per table (default: 50).",
    )
    args = parser.parse_args()
    return inspect_database(args.db, args.output, args.thread_id, args.limit)


if __name__ == "__main__":
    raise SystemExit(main())
