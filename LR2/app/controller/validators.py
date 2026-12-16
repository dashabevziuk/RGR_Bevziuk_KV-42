"""Перетворення та перевірка значень, введених користувачем.

Це перший рівень контролю (на боці застосунку). Остаточно цілісність
даних гарантує PostgreSQL обмеженнями схеми.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal, InvalidOperation
from typing import Any

from app.model.schema import Column

TRUE_WORDS = {"true", "t", "1", "y", "yes", "так", "т", "+"}
FALSE_WORDS = {"false", "f", "0", "n", "no", "ні", "н", "-"}

INT_MIN, INT_MAX = -2_147_483_648, 2_147_483_647


class ValidationError(ValueError):
    pass


def parse_int(raw: str, label: str = "значення") -> int:
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError(f"«{label}»: очікується ціле число, отримано «{raw}».") from None
    if not INT_MIN <= value <= INT_MAX:
        raise ValidationError(f"«{label}»: число виходить за межі типу integer.")
    return value


def parse_date(raw: str, label: str = "дата") -> dt.date:
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        raise ValidationError(f"«{label}»: очікується дата у форматі РРРР-ММ-ДД, отримано «{raw}».") from None


def parse_decimal(raw: str, label: str = "значення") -> Decimal:
    try:
        value = Decimal(raw.replace(",", "."))
    except InvalidOperation:
        raise ValidationError(f"«{label}»: очікується число (наприклад 14500.00), отримано «{raw}».") from None
    if not value.is_finite() or abs(value) >= Decimal("1000000000000"):
        raise ValidationError(f"«{label}»: число занадто велике.")
    return value.quantize(Decimal("0.01"))


def parse_datetime(raw: str, label: str = "дата і час") -> dt.datetime:
    try:
        return dt.datetime.fromisoformat(raw)
    except ValueError:
        raise ValidationError(
            f"«{label}»: очікується формат РРРР-ММ-ДД ГГ:ХХ[:СС], отримано «{raw}».") from None


def parse_bool(raw: str, label: str = "значення") -> bool:
    low = raw.lower()
    if low in TRUE_WORDS:
        return True
    if low in FALSE_WORDS:
        return False
    raise ValidationError(f"«{label}»: очікується True або False.")


def parse_value(column: Column, raw: str) -> Any:
    """Перетворити введений рядок у значення Python відповідного типу.

    Порожній рядок означає NULL (якщо стовпець допускає NULL).
    Перевірку NOT NULL для обов'язкових полів навмисно залишено базі даних,
    щоб продемонструвати обробку помилки NotNullViolation.
    """
    raw = raw.strip()
    if raw == "" or raw.upper() == "NULL":
        return None
    if column.type == "int":
        return parse_int(raw, column.name)
    if column.type == "decimal":
        return parse_decimal(raw, column.name)
    if column.type == "date":
        return parse_date(raw, column.name)
    if column.type == "datetime":
        return parse_datetime(raw, column.name)
    if column.type == "bool":
        return parse_bool(raw, column.name)
    if column.max_len is not None and len(raw) > column.max_len:
        raise ValidationError(
            f"«{column.name}»: максимальна довжина {column.max_len} символів, введено {len(raw)}.")
    return raw


def parse_positive_count(raw: str, limit: int = 1_000_000) -> int:
    value = parse_int(raw, "кількість")
    if not 1 <= value <= limit:
        raise ValidationError(f"Кількість має бути в межах 1..{limit}.")
    return value
