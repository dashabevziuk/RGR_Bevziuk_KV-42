"""Підключення до PostgreSQL через psycopg 3."""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Iterator

import psycopg

from app.model.errors import DatabaseError, translate_error


class Database:
    """Тонка обгортка над з'єднанням psycopg.

    Кожна операція застосунку виконується в окремій транзакції:
    успіх -> COMMIT, будь-яка помилка -> ROLLBACK і перетворення
    винятку psycopg у DatabaseError із зрозумілим повідомленням.
    """

    def __init__(self, conninfo: dict[str, Any]):
        self._conninfo = conninfo
        self._conn: psycopg.Connection | None = None

    def connect(self) -> None:
        try:
            self._conn = psycopg.connect(**self._conninfo)
        except psycopg.Error as exc:
            raise translate_error(exc, operation="connect") from exc

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    @property
    def connection(self) -> psycopg.Connection:
        if self._conn is None:
            raise DatabaseError("Немає з'єднання з базою даних.")
        return self._conn

    @contextmanager
    def transaction(self, operation: str = "query") -> Iterator[psycopg.Cursor]:
        """Курсор у межах транзакції з автоматичним COMMIT/ROLLBACK."""
        conn = self.connection
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except psycopg.Error as exc:
            conn.rollback()
            raise translate_error(exc, operation=operation) from exc
        except Exception:
            conn.rollback()
            raise

    def fetch(self, query, params=None, operation: str = "query"):
        """Виконати SELECT; повертає (назви стовпців, рядки, час у мс)."""
        with self.transaction(operation) as cur:
            started = time.perf_counter()
            cur.execute(query, params)
            rows = cur.fetchall()
            elapsed_ms = (time.perf_counter() - started) * 1000
            columns = [d.name for d in cur.description] if cur.description else []
        return columns, rows, elapsed_ms

    def execute(self, query, params=None, operation: str = "query") -> tuple[int, float]:
        """Виконати DML; повертає (кількість змінених рядків, час у мс)."""
        with self.transaction(operation) as cur:
            started = time.perf_counter()
            cur.execute(query, params)
            elapsed_ms = (time.perf_counter() - started) * 1000
            return cur.rowcount, elapsed_ms
