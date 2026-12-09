"""CRUD-операції над таблицями БД.

Назви таблиць і стовпців беруться тільки з метаданих (app/model/schema.py)
і вставляються в SQL через psycopg.sql.Identifier. Усі значення,
введені користувачем, передаються як параметри запиту (%s) —
конкатенація значень у текст SQL не використовується.
"""
from __future__ import annotations

from typing import Any

from psycopg import sql

from app.model.database import Database
from app.model.schema import TABLES, Table, children_of


def _ident(name: str) -> sql.Identifier:
    return sql.Identifier(name)


def _pk_condition(table: Table) -> sql.Composed:
    """"PK1" = %s AND "PK2" = %s ..."""
    return sql.SQL(" AND ").join(
        sql.SQL("{} = %s").format(_ident(c)) for c in table.pk
    )


class TableRepository:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def table(name: str) -> Table:
        return TABLES[name]

    # ---------------------------------------------------------------- read
    def count(self, table_name: str) -> int:
        t = self.table(table_name)
        q = sql.SQL("SELECT count(*) FROM {}").format(_ident(t.name))
        _, rows, _ = self.db.fetch(q)
        return rows[0][0]

    def list_rows(self, table_name: str, limit: int = 20, offset: int = 0):
        t = self.table(table_name)
        q = sql.SQL("SELECT {cols} FROM {tbl} ORDER BY {order} LIMIT %s OFFSET %s").format(
            cols=sql.SQL(", ").join(_ident(c.name) for c in t.columns),
            tbl=_ident(t.name),
            order=sql.SQL(", ").join(_ident(c) for c in t.pk),
        )
        return self.db.fetch(q, (limit, offset))

    def get_by_pk(self, table_name: str, pk_values: list[Any]):
        t = self.table(table_name)
        q = sql.SQL("SELECT {cols} FROM {tbl} WHERE {cond}").format(
            cols=sql.SQL(", ").join(_ident(c.name) for c in t.columns),
            tbl=_ident(t.name),
            cond=_pk_condition(t),
        )
        columns, rows, _ = self.db.fetch(q, pk_values)
        return (columns, rows[0]) if rows else (columns, None)

    def dependents(self, table_name: str, pk_values: list[Any]) -> list[tuple[str, str, int]]:
        """Скільки рядків у дочірніх таблицях посилаються на запис.

        Повертає список (дочірня таблиця, ON DELETE дія, кількість рядків).
        """
        result = []
        for fk in children_of(table_name):
            q = sql.SQL("SELECT count(*) FROM {child} WHERE {col} = %s").format(
                child=_ident(fk.child_table), col=_ident(fk.child_column))
            _, rows, _ = self.db.fetch(q, (pk_values[0],))
            result.append((fk.child_table, fk.on_delete, rows[0][0]))
        return result

    # --------------------------------------------------------------- write
    def insert(self, table_name: str, values: dict[str, Any]) -> tuple:
        """INSERT ... RETURNING первинний ключ."""
        t = self.table(table_name)
        cols = list(values.keys())
        if cols:
            q = sql.SQL("INSERT INTO {tbl} ({cols}) VALUES ({vals}) RETURNING {pk}").format(
                tbl=_ident(t.name),
                cols=sql.SQL(", ").join(_ident(c) for c in cols),
                vals=sql.SQL(", ").join([sql.Placeholder()] * len(cols)),
                pk=sql.SQL(", ").join(_ident(c) for c in t.pk),
            )
        else:
            q = sql.SQL("INSERT INTO {tbl} DEFAULT VALUES RETURNING {pk}").format(
                tbl=_ident(t.name),
                pk=sql.SQL(", ").join(_ident(c) for c in t.pk),
            )
        _, rows, _ = self.db.fetch(q, list(values.values()), operation="insert")
        return tuple(rows[0])

    def update(self, table_name: str, pk_values: list[Any], values: dict[str, Any]) -> int:
        t = self.table(table_name)
        q = sql.SQL("UPDATE {tbl} SET {assign} WHERE {cond}").format(
            tbl=_ident(t.name),
            assign=sql.SQL(", ").join(
                sql.SQL("{} = %s").format(_ident(c)) for c in values),
            cond=_pk_condition(t),
        )
        count, _ = self.db.execute(q, [*values.values(), *pk_values], operation="update")
        return count

    def delete(self, table_name: str, pk_values: list[Any]) -> int:
        t = self.table(table_name)
        q = sql.SQL("DELETE FROM {tbl} WHERE {cond}").format(
            tbl=_ident(t.name), cond=_pk_condition(t))
        count, _ = self.db.execute(q, pk_values, operation="delete")
        return count
