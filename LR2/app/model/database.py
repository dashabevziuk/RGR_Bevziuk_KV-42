"""Підключення до PostgreSQL засобами SQLAlchemy 2.x (драйвер psycopg 3).

ЛР2: альтернативна реалізація компонента Model на ORM.
Інтерфейс класу Database збережено з РГР (конструктор із параметрами
підключення, connect(), close()), тому main.py і Controller не змінюються.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.model.errors import DatabaseError, translate_error


class Database:
    """Фабрика сесій SQLAlchemy.

    Кожна операція Model виконується в окремій сесії/транзакції:
    успіх -> session.commit(), помилка -> session.rollback() і перетворення
    винятку SQLAlchemy (з оригінальним винятком psycopg усередині) у
    DatabaseError із зрозумілим повідомленням — так само, як у РГР.
    """

    def __init__(self, conninfo: dict[str, Any]):
        self._conninfo = conninfo
        self.engine = None
        self._session_factory: sessionmaker[Session] | None = None

    def connect(self) -> None:
        ci = self._conninfo
        url = URL.create(
            "postgresql+psycopg",
            username=ci.get("user"),
            password=ci.get("password") or None,
            host=ci.get("host"),
            port=ci.get("port"),
            database=ci.get("dbname"),
        )
        self.engine = create_engine(
            url,
            connect_args={"connect_timeout": ci.get("connect_timeout", 5)},
            pool_pre_ping=True,
        )
        self._session_factory = sessionmaker(self.engine, expire_on_commit=False)
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except DBAPIError as exc:
            raise translate_error(exc.orig, operation="connect") from exc

    def close(self) -> None:
        if self.engine is not None:
            self.engine.dispose()
            self.engine = None

    @contextmanager
    def session(self, operation: str = "query") -> Iterator[Session]:
        """Сесія ORM у межах однієї транзакції з автоматичним commit/rollback."""
        if self._session_factory is None:
            raise DatabaseError("Немає з'єднання з базою даних.")
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except DBAPIError as exc:
            session.rollback()
            raise translate_error(exc.orig, operation=operation) from exc
        except SQLAlchemyError as exc:
            session.rollback()
            raise DatabaseError("Помилка ORM під час роботи з базою даних.") from exc
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @contextmanager
    def timer(self) -> Iterator[list[float]]:
        """Вимірювання часу виконання в мілісекундах: with db.timer() as t: ...; t[0]."""
        holder: list[float] = [0.0]
        started = time.perf_counter()
        try:
            yield holder
        finally:
            holder[0] = (time.perf_counter() - started) * 1000
