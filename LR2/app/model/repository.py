"""CRUD-операції над таблицями БД засобами SQLAlchemy ORM.

Функціональний інтерфейс збережено з РГР:
    count(table) -> int
    list_rows(table, limit, offset) -> (стовпці, рядки, час_мс)
    get_by_pk(table, pk_values) -> (стовпці, рядок | None)
    dependents(table, pk_values) -> [(дочірня таблиця, ON DELETE, кількість)]
    insert(table, values) -> кортеж первинного ключа
    update(table, pk_values, values) -> кількість змінених рядків
    delete(table, pk_values) -> кількість вилучених рядків
Ключі словника values і назви стовпців у результатах — це назви стовпців БД
(як у app/model/schema.py), тому Controller працює без змін.
Замість ручних SQL-рядків використовуються Session, select(), add(),
delete(), commit()/rollback().
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, inspect, select

from app.model.database import Database
from app.model.orm_models import MODELS
from app.model.schema import TABLES, Table, children_of


def _attr(model, column_name: str):
    """ORM-атрибут класу, відображений на стовпець БД з указаною назвою."""
    mapper = inspect(model)
    prop = mapper.get_property_by_column(model.__table__.c[column_name])
    return getattr(model, prop.key)


def _row(obj, table: Table) -> tuple:
    """Значення об'єкта у порядку стовпців таблиці (як рядок результату SQL)."""
    return tuple(getattr(obj, _attr(type(obj), c.name).key) for c in table.columns)


class TableRepository:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def table(name: str) -> Table:
        return TABLES[name]

    # ---------------------------------------------------------------- read
    def count(self, table_name: str) -> int:
        model = MODELS[table_name]
        with self.db.session() as s:
            return s.scalar(select(func.count()).select_from(model))

    def list_rows(self, table_name: str, limit: int = 20, offset: int = 0):
        t, model = self.table(table_name), MODELS[table_name]
        stmt = (select(model)
                .order_by(*[_attr(model, c) for c in t.pk])
                .limit(limit).offset(offset))
        with self.db.session() as s, self.db.timer() as ms:
            objects = s.scalars(stmt).all()
            rows = [_row(o, t) for o in objects]
        return [c.name for c in t.columns], rows, ms[0]

    def get_by_pk(self, table_name: str, pk_values: list[Any]):
        t, model = self.table(table_name), MODELS[table_name]
        with self.db.session() as s:
            obj = s.get(model, tuple(pk_values))
            row = _row(obj, t) if obj is not None else None
        return [c.name for c in t.columns], row

    def dependents(self, table_name: str, pk_values: list[Any]) -> list[tuple[str, str, int]]:
        result = []
        with self.db.session() as s:
            for fk in children_of(table_name):
                child = MODELS[fk.child_table]
                cnt = s.scalar(select(func.count()).select_from(child)
                               .where(_attr(child, fk.child_column) == pk_values[0]))
                result.append((fk.child_table, fk.on_delete, cnt))
        return result

    # --------------------------------------------------------------- write
    def insert(self, table_name: str, values: dict[str, Any]) -> tuple:
        model = MODELS[table_name]
        obj = model(**{_attr(model, col).key: v for col, v in values.items()})
        with self.db.session(operation="insert") as s:
            s.add(obj)
            s.flush()                      # INSERT ... RETURNING первинний ключ
            pk = inspect(model).primary_key_from_instance(obj)
        return tuple(pk)

    def update(self, table_name: str, pk_values: list[Any], values: dict[str, Any]) -> int:
        model = MODELS[table_name]
        with self.db.session(operation="update") as s:
            obj = s.get(model, tuple(pk_values))
            if obj is None:
                return 0
            for col, v in values.items():
                setattr(obj, _attr(model, col).key, v)
            s.flush()                      # UPDATE лише змінених стовпців
        return 1

    def delete(self, table_name: str, pk_values: list[Any]) -> int:
        model = MODELS[table_name]
        with self.db.session(operation="delete") as s:
            obj = s.get(model, tuple(pk_values))
            if obj is None:
                return 0
            s.delete(obj)                  # ON DELETE-дії виконує PostgreSQL
            s.flush()
        return 1
