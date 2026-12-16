"""Перетворення винятків PostgreSQL/psycopg у зрозумілі користувачу повідомлення.

Системний текст винятку користувачу не показується: застосунок аналізує
тип винятку (SQLSTATE) та ім'я порушеного обмеження (diag.constraint_name)
і формує власне повідомлення українською мовою.
"""
from __future__ import annotations

import psycopg
from psycopg import errors as pg_errors


class DatabaseError(Exception):
    """Помилка роботи з БД, повідомлення якої можна показати користувачу."""

    def __init__(self, message: str, sqlstate: str | None = None):
        super().__init__(message)
        self.message = message
        self.sqlstate = sqlstate


# Повідомлення для порушень зовнішніх ключів:
#   'child'  — вставка/оновлення дочірнього запису з неіснуючим посиланням;
#   'parent' — видалення/оновлення батьківського запису, на який є посилання.
FK_MESSAGES = {
    "property_landlord_fkey": {
        "child": "Орендодавця з указаним ID не існує.",
        "parent": "Неможливо змінити орендодавця: на нього посилаються об'єкти.",
    },
    "lease_tenant_fkey": {
        "child": "Орендаря з указаним ID не існує.",
        "parent": "Неможливо видалити орендаря: у нього є договори оренди "
                  "(ON DELETE RESTRICT). Історія договорів має зберігатися.",
    },
    "lease_property_fkey": {
        "child": "Житлового об'єкта з указаним ID не існує.",
        "parent": "Неможливо видалити об'єкт: його вже здавали в оренду "
                  "(ON DELETE RESTRICT). Якщо видаляється орендодавець, каскадне "
                  "видалення його об'єктів теж блокується цим обмеженням.",
    },
    "lease_agent_fkey": {
        "child": "Ріелтора з указаним ID не існує.",
        "parent": "Неможливо змінити ріелтора: на нього посилаються договори.",
    },
}

UNIQUE_MESSAGES = {
    "landlord_phone_key": "Орендодавець з таким телефоном уже є (обмеження UNIQUE).",
    "tenant_email_key": "Орендар з таким email уже є (обмеження UNIQUE).",
    "landlord_pkey": "Орендодавець з таким ID уже існує.",
    "property_pkey": "Об'єкт з таким ID уже існує.",
    "tenant_pkey": "Орендар з таким ID уже існує.",
    "agent_pkey": "Ріелтор з таким ID уже існує.",
    "lease_pkey": "Договір з таким номером уже існує.",
}

CHECK_MESSAGES = {
    "chk_landlord_phone": "Телефон має бути у форматі +380XXXXXXXXX (9 цифр після +380).",
    "chk_landlord_names": "Ім'я та прізвище орендодавця не можуть бути порожніми.",
    "chk_property_rooms": "Кількість кімнат має бути від 1 до 10.",
    "chk_property_area": "Площа має бути більшою за 0.",
    "chk_property_price": "Ціна оренди об'єкта має бути більшою за 0.",
    "chk_tenant_email": "Email має бути у форматі name@domain.zone.",
    "chk_tenant_names": "Ім'я та прізвище орендаря не можуть бути порожніми.",
    "chk_agent_names": "Ім'я та прізвище ріелтора не можуть бути порожніми.",
    "chk_lease_dates": "Дата завершення договору має бути пізніше дати початку.",
    "chk_lease_rent": "Орендна плата має бути більшою за 0.",
    "chk_lease_deposit": "Застава не може бути від'ємною.",
    "chk_lease_status": "Недопустимий статус. Дозволені: Активний, Завершений, Розірваний.",
}


def translate_error(exc: psycopg.Error, operation: str = "query") -> DatabaseError:
    """Сформувати DatabaseError з винятку psycopg.

    У ЛР2 сюди передається exc.orig — оригінальний виняток psycopg, який
    SQLAlchemy загортає у sqlalchemy.exc.DBAPIError (IntegrityError тощо).
    """
    diag = getattr(exc, "diag", None)
    constraint = getattr(diag, "constraint_name", None) if diag else None
    column = getattr(diag, "column_name", None) if diag else None
    sqlstate = getattr(exc, "sqlstate", None)

    if isinstance(exc, pg_errors.ForeignKeyViolation):
        side = "parent" if operation in ("delete",) else "child"
        # оновлення батьківського ключа теж дає порушення на стороні 'parent',
        # але в цьому застосунку первинні ключі не редагуються
        msg = FK_MESSAGES.get(constraint, {}).get(
            side, "Порушено зв'язок між таблицями (зовнішній ключ).")
        return DatabaseError(msg, sqlstate)

    if isinstance(exc, pg_errors.UniqueViolation):
        return DatabaseError(UNIQUE_MESSAGES.get(
            constraint, "Запис з такими значеннями вже існує (UNIQUE)."), sqlstate)

    if isinstance(exc, pg_errors.CheckViolation):
        return DatabaseError(CHECK_MESSAGES.get(
            constraint, "Значення не відповідають обмеженню CHECK."), sqlstate)

    if isinstance(exc, pg_errors.NotNullViolation):
        field = f" «{column}»" if column else ""
        return DatabaseError(f"Поле{field} є обов'язковим (NOT NULL).", sqlstate)

    if isinstance(exc, pg_errors.StringDataRightTruncation):
        return DatabaseError("Рядок занадто довгий для цього поля.", sqlstate)

    if isinstance(exc, pg_errors.NumericValueOutOfRange):
        return DatabaseError("Число виходить за допустимі межі.", sqlstate)

    if isinstance(exc, (pg_errors.InvalidDatetimeFormat, pg_errors.DatetimeFieldOverflow)):
        return DatabaseError("Некоректна дата. Використовуйте формат РРРР-ММ-ДД.", sqlstate)

    if isinstance(exc, pg_errors.DataError):
        return DatabaseError("Некоректний формат даних.", sqlstate)

    if isinstance(exc, pg_errors.QueryCanceled):
        return DatabaseError("Запит перервано (перевищено час виконання).", sqlstate)

    if isinstance(exc, psycopg.OperationalError):
        if operation == "connect":
            return DatabaseError(
                "Не вдалося підключитися до PostgreSQL. Перевірте параметри у файлі .env "
                "(DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD) і чи запущено сервер.",
                sqlstate)
        return DatabaseError("Втрачено з'єднання з базою даних.", sqlstate)

    if isinstance(exc, pg_errors.RaiseException):
        # ЛР2: повідомлення, сформоване нашою тригерною функцією (RAISE EXCEPTION),
        # — це текст правила предметної області, а не системний текст СУБД
        primary = getattr(diag, "message_primary", None) if diag else None
        return DatabaseError(primary or "Операцію відхилено тригером бази даних.", sqlstate)

    code = f" (SQLSTATE {sqlstate})" if sqlstate else ""
    return DatabaseError(f"Помилка під час роботи з базою даних{code}.", sqlstate)
