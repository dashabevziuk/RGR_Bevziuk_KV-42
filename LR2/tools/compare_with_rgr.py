"""Перевірка узгодженості: результати пошуку ORM-версії Model (ЛР2)
порівнюються з результатами SQL-запитів РГР (psycopg, ті самі параметри).

Запуск із кореня проєкту:  python -m tools.compare_with_rgr
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg  # noqa: E402

from app.config import get_conninfo  # noqa: E402
from app.model.database import Database  # noqa: E402
from app.model.search import SearchRepository  # noqa: E402
from tools import rgr_search_sql  # noqa: E402

CASES = {
    "leases_by_tenant": {"last_name": "Кра%", "date_from": dt.date(2025, 1, 1),
                         "date_to": dt.date(2025, 6, 30), "is_furnished": True},
    "agency_revenue": {"date_from": dt.date(2025, 1, 1), "date_to": dt.date(2025, 12, 31),
                       "status": "%", "is_furnished": True,
                       "min_sum": Decimal("0"), "max_sum": Decimal("999999999")},
    "city_market": {"city": "%", "rooms_from": 1, "rooms_to": 2, "area_from": Decimal("30"),
                    "area_to": Decimal("70"), "min_leases": 1},
}


def main() -> int:
    ci = get_conninfo()
    db = Database(ci)
    db.connect()
    orm = SearchRepository(db)
    ok = True
    with psycopg.connect(**ci) as conn:
        for key, params in CASES.items():
            with conn.cursor() as cur:
                cur.execute(rgr_search_sql.QUERIES[key].sql, params)
                sql_cols = [d.name for d in cur.description]
                sql_rows = [tuple(r) for r in cur.fetchall()]
            orm_cols, orm_rows, _ = orm.run(key, params)
            same = sql_cols == orm_cols and sql_rows == orm_rows
            ok &= same
            print(f"{key:20s} SQL (РГР): {len(sql_rows):5d} рядків | ORM (ЛР2): {len(orm_rows):5d} рядків"
                  f" | стовпці {'збігаються' if sql_cols == orm_cols else 'РІЗНІ'}"
                  f" | дані {'ідентичні' if sql_rows == orm_rows else 'РІЗНІ'}")
    db.close()
    print("Результат: ORM-версія повертає ті самі дані, що й SQL-версія РГР."
          if ok else "Результат: виявлено розбіжності!")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
