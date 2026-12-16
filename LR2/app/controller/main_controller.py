"""Controller: керує сценаріями роботи, зв'язує View і Model."""
from __future__ import annotations

from typing import Any, Callable

from app.controller.validators import (
    ValidationError, parse_bool, parse_date, parse_decimal, parse_int, parse_positive_count,
    parse_value,
)
from app.model.database import Database
from app.model.errors import DatabaseError
from app.model.generator import DataGenerator
from app.model.repository import TableRepository
from app.model.schema import TABLE_ORDER, TABLES, Table
from app.model.search import QUERIES, SearchRepository
from app.view.console_view import ConsoleView

ON_DELETE_TEXT = {
    "RESTRICT": "видалення заборонене, поки є посилання",
    "CASCADE": "пов'язані рядки буде видалено автоматично",
    "SET NULL": "у пов'язаних рядках зовнішній ключ стане NULL",
}


class MainController:
    def __init__(self, db: Database, view: ConsoleView | None = None):
        self.db = db
        self.view = view or ConsoleView()
        self.repo = TableRepository(db)
        self.generator = DataGenerator(db)
        self.search = SearchRepository(db)

    # ================================================================ меню
    def run(self) -> None:
        actions: dict[str, tuple[str, Callable[[], None]]] = {
            "1": ("Переглянути дані таблиці", self.show_table),
            "2": ("Додати запис", self.insert_row),
            "3": ("Редагувати запис", self.update_row),
            "4": ("Видалити запис", self.delete_row),
            "5": ("Згенерувати випадкові дані (SQL)", self.generate_data),
            "6": ("Пошук (параметризовані запити)", self.search_menu),
            "7": ("Кількість записів у таблицях", self.show_counts),
            "0": ("Вихід", lambda: None),
        }
        while True:
            self.view.show_menu("Оренда житла — головне меню",
                                [(k, v[0]) for k, v in actions.items()])
            choice = self.view.ask("Оберіть пункт меню")
            if choice == "0":
                self.view.message("Роботу завершено.")
                return
            if choice not in actions:
                self.view.error("Немає такого пункту меню.")
                continue
            self._safe(actions[choice][1])

    def _safe(self, action: Callable[[], None]) -> None:
        """Виконати сценарій, перехопивши помилки вводу та БД."""
        try:
            action()
        except ValidationError as exc:
            self.view.error(str(exc))
        except DatabaseError as exc:
            self.view.error(exc.message)
        except (KeyboardInterrupt, EOFError):
            print()
            self.view.message("Дію скасовано.")

    def _choose_table(self) -> Table:
        items = [(str(i), f"{TABLES[n].name} — {TABLES[n].title}")
                 for i, n in enumerate(TABLE_ORDER, start=1)]
        for key, label in items:
            print(f"  {key}. {label}")
        raw = self.view.ask("Номер таблиці")
        idx = parse_int(raw, "номер таблиці")
        if not 1 <= idx <= len(TABLE_ORDER):
            raise ValidationError("Немає таблиці з таким номером.")
        return TABLES[TABLE_ORDER[idx - 1]]

    def _ask_pk(self, table: Table) -> list[int]:
        return [parse_int(self.view.ask(f"{c.name} ({c.title})"), c.name) for c in table.pk_columns]

    # ============================================================ перегляд
    def show_table(self) -> None:
        self.view.header("Перегляд таблиці")
        table = self._choose_table()
        total = self.repo.count(table.name)
        limit = parse_int(self.view.ask("Скільки рядків показати", "20"), "кількість")
        offset = parse_int(self.view.ask("Пропустити рядків (OFFSET)", "0"), "зсув")
        columns, rows, ms = self.repo.list_rows(table.name, limit, offset)
        self.view.show_table(columns, rows)
        self.view.message(f"Усього в таблиці «{table.name}»: {total} рядків. "
                          f"Показано {len(rows)} (з {offset + 1}). Час: {ms:.2f} мс")

    def show_counts(self) -> None:
        self.view.header("Кількість записів")
        rows = [(n, TABLES[n].title, self.repo.count(n)) for n in TABLE_ORDER]
        self.view.show_table(["Таблиця", "Опис", "Рядків"], rows)

    # ============================================================ внесення
    def insert_row(self) -> None:
        self.view.header("Додавання запису")
        table = self._choose_table()
        self.view.message("Порожнє значення: для полів зі значенням за замовчуванням — DEFAULT, "
                          "для решти — NULL. Дата: РРРР-ММ-ДД, сума: 14500.00, "
                          "логічне: True/False.")
        values: dict[str, Any] = {}
        for col in table.insertable_columns:
            hint = " (необов'язково)" if col.nullable or col.has_default else ""
            raw = self.view.ask(f"{col.name} — {col.title}{hint}")
            value = parse_value(col, raw)
            if value is None and col.has_default:
                continue                      # нехай БД підставить DEFAULT
            values[col.name] = value
        pk = self.repo.insert(table.name, values)
        self.view.success(f"Запис додано. Первинний ключ: {', '.join(map(str, pk))}")
        columns, row = self.repo.get_by_pk(table.name, list(pk))
        if row:
            self.view.show_table(columns, [row])

    # ========================================================= редагування
    def update_row(self) -> None:
        self.view.header("Редагування запису")
        table = self._choose_table()
        pk = self._ask_pk(table)
        columns, row = self.repo.get_by_pk(table.name, pk)
        if row is None:
            self.view.error("Запис з таким ключем не знайдено.")
            return
        self.view.message("Поточні значення:")
        self.view.show_record(columns, row)
        self.view.message("Enter — залишити без змін, NULL — очистити поле.")
        current = dict(zip(columns, row))
        changes: dict[str, Any] = {}
        for col in table.editable_columns:
            old = current[col.name]
            raw = self.view.ask(f"{col.name} — {col.title}", self.view._fmt(old))
            if raw == self.view._fmt(old):
                continue
            changes[col.name] = parse_value(col, raw)
        if not changes:
            self.view.message("Змін не внесено.")
            return
        count = self.repo.update(table.name, pk, changes)
        self.view.success(f"Оновлено рядків: {count}")
        columns, row = self.repo.get_by_pk(table.name, pk)
        self.view.show_table(columns, [row])

    # ========================================================== вилучення
    def delete_row(self) -> None:
        self.view.header("Видалення запису")
        table = self._choose_table()
        pk = self._ask_pk(table)
        columns, row = self.repo.get_by_pk(table.name, pk)
        if row is None:
            self.view.error("Запис з таким ключем не знайдено.")
            return
        self.view.show_table(columns, [row])

        before = self.repo.dependents(table.name, pk)
        for child, action, cnt in before:
            self.view.message(f"Посилань з «{child}»: {cnt}. ON DELETE {action} — "
                              f"{ON_DELETE_TEXT[action]}.")
        if not self.view.confirm("Видалити запис?"):
            self.view.message("Видалення скасовано.")
            return

        count = self.repo.delete(table.name, pk)
        self.view.success(f"Видалено рядків з «{table.name}»: {count}")
        after = self.repo.dependents(table.name, pk)
        for (child, action, cnt_before), (_, _, cnt_after) in zip(before, after):
            if cnt_before:
                self.view.message(f"«{child}» ({action}): посилань було {cnt_before}, "
                                  f"стало {cnt_after}.")

    # ========================================================== генерація
    def generate_data(self) -> None:
        self.view.header("Генерація псевдовипадкових даних засобами SQL")
        table = self._choose_table()
        n = parse_positive_count(self.view.ask("Кількість записів для генерації"))
        if self.view.confirm("Показати SQL-запит генерації?"):
            self.view.show_sql(self.generator.sql_for(table.name))
        before = self.repo.count(table.name)
        inserted, ms = self.generator.generate(table.name, n)
        total = self.repo.count(table.name)
        self.view.success(f"Згенеровано та вставлено {inserted} рядків у «{table.name}» "
                          f"за {ms:.2f} мс. Було {before}, стало {total}.")
        if inserted < n:
            self.view.message("Частину рядків відкинуто, щоб не порушити UNIQUE/PK "
                              "(ON CONFLICT DO NOTHING).")
        columns, rows, _ = self.repo.list_rows(table.name, 10, max(total - 10, 0))
        self.view.message("Останні згенеровані рядки:")
        self.view.show_table(columns, rows)

    # ============================================================== пошук
    def search_menu(self) -> None:
        handlers = {
            "1": ("leases_by_tenant", self._params_leases_by_tenant),
            "2": ("agency_revenue", self._params_agency_revenue),
            "3": ("city_market", self._params_city_market),
        }
        self.view.show_menu("Пошук", [(k, QUERIES[v[0]].title) for k, v in handlers.items()])
        choice = self.view.ask("Оберіть запит")
        if choice not in handlers:
            self.view.error("Немає такого запиту.")
            return
        key, ask_params = handlers[choice]
        query = QUERIES[key]
        self.view.header(query.title)
        self.view.message(query.description)
        self.view.message("Шаблон LIKE: % — будь-яка кількість символів, _ — один символ.")
        params = ask_params()
        columns, rows, ms = self.search.run(key, params)
        self.view.show_table(columns, rows, max_rows=20)
        self.view.show_timing(len(rows), ms)

    def _date_range(self, d_from: str, d_to: str) -> tuple:
        date_from = parse_date(self.view.ask("Дата початку договору ВІД (РРРР-ММ-ДД)", d_from))
        date_to = parse_date(self.view.ask("Дата початку договору ДО (РРРР-ММ-ДД)", d_to))
        if date_from > date_to:
            raise ValidationError("Початкова дата більша за кінцеву.")
        return date_from, date_to

    def _int_range(self, label: str, lo: str, hi: str) -> tuple[int, int]:
        a = parse_int(self.view.ask(f"{label} ВІД", lo), label)
        b = parse_int(self.view.ask(f"{label} ДО", hi), label)
        if a > b:
            raise ValidationError(f"«{label}»: нижня межа більша за верхню.")
        return a, b

    def _dec_range(self, label: str, lo: str, hi: str):
        a = parse_decimal(self.view.ask(f"{label} ВІД", lo), label)
        b = parse_decimal(self.view.ask(f"{label} ДО", hi), label)
        if a > b:
            raise ValidationError(f"«{label}»: нижня межа більша за верхню.")
        return a, b

    def _params_leases_by_tenant(self) -> dict:
        last_name = self.view.ask("Прізвище орендаря (шаблон LIKE)", "Кра%")
        date_from, date_to = self._date_range("2025-01-01", "2025-06-30")
        is_furnished = parse_bool(self.view.ask("Умебльоване житло? (True/False)", "True"))
        return {"last_name": last_name, "date_from": date_from,
                "date_to": date_to, "is_furnished": is_furnished}

    def _params_agency_revenue(self) -> dict:
        date_from, date_to = self._date_range("2025-01-01", "2025-12-31")
        status = self.view.ask("Статус договору (шаблон LIKE)", "%")
        is_furnished = parse_bool(self.view.ask("Умебльоване житло? (True/False)", "True"))
        min_sum, max_sum = self._dec_range("Сума плат, грн", "0", "999999999")
        return {"date_from": date_from, "date_to": date_to, "status": status,
                "is_furnished": is_furnished, "min_sum": min_sum, "max_sum": max_sum}

    def _params_city_market(self) -> dict:
        city = self.view.ask("Місто (шаблон LIKE)", "%")
        rooms_from, rooms_to = self._int_range("Кількість кімнат", "1", "2")
        area_from, area_to = self._dec_range("Площа, м²", "30", "70")
        min_leases = parse_int(self.view.ask("Мінімум договорів у групі", "1"), "мінімум")
        return {"city": city, "rooms_from": rooms_from, "rooms_to": rooms_to,
                "area_from": area_from, "area_to": area_to, "min_leases": min_leases}
