"""View: увесь ввід/вивід у консоль.

View нічого не знає про БД і SQL — лише показує дані, які передав
Controller, і повертає рядки, введені користувачем.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any, Sequence

MAX_CELL = 40


class ConsoleView:
    # ------------------------------------------------------------ вивід
    @staticmethod
    def header(text: str) -> None:
        line = "=" * max(60, len(text) + 4)
        print(f"\n{line}\n  {text}\n{line}")

    @staticmethod
    def message(text: str) -> None:
        print(f"[i] {text}")

    @staticmethod
    def success(text: str) -> None:
        print(f"[OK] {text}")

    @staticmethod
    def error(text: str) -> None:
        print(f"[ПОМИЛКА] {text}")

    @staticmethod
    def show_menu(title: str, items: Sequence[tuple[str, str]]) -> None:
        ConsoleView.header(title)
        for key, label in items:
            print(f"  {key:>2}. {label}")

    @staticmethod
    def _fmt(value: Any) -> str:
        if value is None:
            return "NULL"
        if isinstance(value, bool):
            return "True" if value else "False"
        if isinstance(value, dt.datetime):
            return value.isoformat(sep=" ")
        if isinstance(value, dt.date):
            return value.isoformat()
        if isinstance(value, Decimal):
            return f"{value:f}"
        text = str(value)
        return text if len(text) <= MAX_CELL else text[: MAX_CELL - 1] + "…"

    @classmethod
    def show_table(cls, columns: Sequence[str], rows: Sequence[Sequence[Any]],
                   max_rows: int | None = None) -> None:
        if not rows:
            print("(немає рядків)")
            return
        shown = rows if max_rows is None else rows[:max_rows]
        cells = [[cls._fmt(v) for v in row] for row in shown]
        widths = [len(c) for c in columns]
        for row in cells:
            widths = [max(w, len(v)) for w, v in zip(widths, row)]
        sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
        print(sep)
        print("| " + " | ".join(c.ljust(w) for c, w in zip(columns, widths)) + " |")
        print(sep.replace("-", "="))
        for row in cells:
            print("| " + " | ".join(v.ljust(w) for v, w in zip(row, widths)) + " |")
        print(sep)
        if max_rows is not None and len(rows) > max_rows:
            print(f"... показано {max_rows} з {len(rows)} рядків")

    @staticmethod
    def show_record(columns: Sequence[str], row: Sequence[Any]) -> None:
        width = max(len(c) for c in columns)
        for c, v in zip(columns, row):
            print(f"  {c.ljust(width)} : {ConsoleView._fmt(v)}")

    @staticmethod
    def show_timing(rows: int, elapsed_ms: float) -> None:
        print(f"Знайдено рядків: {rows}. Час виконання запиту: {elapsed_ms:.2f} мс")

    @staticmethod
    def show_sql(sql_text: str) -> None:
        print("SQL-запит:")
        for line in sql_text.strip().splitlines():
            print("    " + line)

    # ------------------------------------------------------------- ввід
    @staticmethod
    def ask(prompt: str, default: str | None = None) -> str:
        suffix = f" [{default}]" if default not in (None, "") else ""
        raw = input(f"{prompt}{suffix}: ").strip()
        return raw if raw != "" or default is None else default

    @staticmethod
    def confirm(prompt: str) -> bool:
        return input(f"{prompt} (y/n): ").strip().lower() in ("y", "yes", "т", "так")

    @staticmethod
    def pause() -> None:
        input("\nНатисніть Enter, щоб продовжити...")
