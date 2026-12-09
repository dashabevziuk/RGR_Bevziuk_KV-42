"""Опис структури бази даних (метадані таблиць) для застосунку.

Метадані використовуються:
  * Model — для безпечного формування SQL (назви таблиць/стовпців беруться
    лише звідси і передаються через psycopg.sql.Identifier);
  * Controller — для перевірки введених користувачем значень.

Самі обмеження цілісності (PK, FK, UNIQUE, CHECK, NOT NULL) забезпечує
PostgreSQL — див. sql/01_schema.sql.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Column:
    name: str
    type: str                 # 'int' | 'decimal' | 'str' | 'date' | 'datetime' | 'bool'
    title: str                # підпис для користувача
    max_len: int | None = None
    nullable: bool = False
    identity: bool = False    # генерується БД (GENERATED ... AS IDENTITY)
    has_default: bool = False # має DEFAULT у схемі БД


@dataclass(frozen=True)
class ForeignKey:
    constraint: str
    child_table: str
    child_column: str
    parent_table: str
    parent_column: str
    on_delete: str            # RESTRICT | CASCADE | SET NULL


@dataclass(frozen=True)
class Table:
    name: str
    title: str
    columns: tuple[Column, ...]
    pk: tuple[str, ...]
    order_by: tuple[str, ...] = field(default=())

    def column(self, name: str) -> Column:
        for c in self.columns:
            if c.name == name:
                return c
        raise KeyError(name)

    @property
    def pk_columns(self) -> list[Column]:
        return [self.column(n) for n in self.pk]

    @property
    def editable_columns(self) -> list[Column]:
        """Стовпці, які користувач може змінювати (усе, крім первинного ключа)."""
        return [c for c in self.columns if c.name not in self.pk]

    @property
    def insertable_columns(self) -> list[Column]:
        """Стовпці, які вводить користувач при додаванні (без IDENTITY)."""
        return [c for c in self.columns if not c.identity]


TABLES: dict[str, Table] = {
    "landlord": Table(
        name="landlord", title="Орендодавці",
        columns=(
            Column("landlord_id", "int", "ID орендодавця", identity=True),
            Column("first_name", "str", "Ім'я", max_len=30),
            Column("last_name", "str", "Прізвище", max_len=30),
            Column("phone", "str", "Телефон (+380XXXXXXXXX)", max_len=20),
        ),
        pk=("landlord_id",),
    ),
    "property": Table(
        name="property", title="Житлові об'єкти",
        columns=(
            Column("property_id", "int", "ID об'єкта", identity=True),
            Column("landlord_id", "int", "ID орендодавця"),
            Column("city", "str", "Місто", max_len=40),
            Column("address", "str", "Адреса", max_len=100),
            Column("rooms", "int", "Кімнат"),
            Column("area", "decimal", "Площа, м²"),
            Column("monthly_price", "decimal", "Ціна за місяць, грн"),
            Column("is_furnished", "bool", "Умебльоване", has_default=True),
        ),
        pk=("property_id",),
    ),
    "tenant": Table(
        name="tenant", title="Орендарі",
        columns=(
            Column("tenant_id", "int", "ID орендаря", identity=True),
            Column("first_name", "str", "Ім'я", max_len=30),
            Column("last_name", "str", "Прізвище", max_len=30),
            Column("email", "str", "Email", max_len=60),
        ),
        pk=("tenant_id",),
    ),
    "agent": Table(
        name="agent", title="Ріелтори",
        columns=(
            Column("agent_id", "int", "ID ріелтора", identity=True),
            Column("first_name", "str", "Ім'я", max_len=30),
            Column("last_name", "str", "Прізвище", max_len=30),
            Column("agency", "str", "Агентство", max_len=60),
        ),
        pk=("agent_id",),
    ),
    "lease": Table(
        name="lease", title="Договори оренди",
        columns=(
            Column("lease_id", "int", "Номер договору", identity=True),
            Column("tenant_id", "int", "ID орендаря"),
            Column("property_id", "int", "ID об'єкта"),
            Column("agent_id", "int", "ID ріелтора", nullable=True),
            Column("start_date", "date", "Дата початку", has_default=True),
            Column("end_date", "date", "Дата завершення"),
            Column("monthly_rent", "decimal", "Орендна плата, грн"),
            Column("deposit", "decimal", "Застава, грн", has_default=True),
            Column("status", "str", "Статус", max_len=20, has_default=True),
        ),
        pk=("lease_id",),
    ),
}

# Порядок, у якому таблиці доцільно заповнювати (батьківські — першими)
TABLE_ORDER = ["landlord", "property", "tenant", "agent", "lease"]

FOREIGN_KEYS: tuple[ForeignKey, ...] = (
    ForeignKey("property_landlord_fkey", "property", "landlord_id", "landlord", "landlord_id", "CASCADE"),
    ForeignKey("lease_tenant_fkey", "lease", "tenant_id", "tenant", "tenant_id", "RESTRICT"),
    ForeignKey("lease_property_fkey", "lease", "property_id", "property", "property_id", "RESTRICT"),
    ForeignKey("lease_agent_fkey", "lease", "agent_id", "agent", "agent_id", "SET NULL"),
)


def children_of(table: str) -> list[ForeignKey]:
    """Зовнішні ключі, що посилаються на вказану таблицю."""
    return [fk for fk in FOREIGN_KEYS if fk.parent_table == table]


def parents_of(table: str) -> list[ForeignKey]:
    """Зовнішні ключі вказаної таблиці."""
    return [fk for fk in FOREIGN_KEYS if fk.child_table == table]
