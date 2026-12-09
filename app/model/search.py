"""Параметризовані пошукові запити по кількох таблицях.

Значення фільтрів, введені користувачем, передаються до PostgreSQL
параметрами psycopg (%(name)s) і ніколи не підставляються в текст SQL.
Для кожного запиту вимірюється час виконання в мілісекундах.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.model.database import Database


@dataclass(frozen=True)
class SearchQuery:
    key: str
    title: str
    description: str
    sql: str


# 1. Договори орендарів: LIKE за прізвищем + діапазон дат + логічний фільтр
LEASES_BY_TENANT = SearchQuery(
    key="leases_by_tenant",
    title="Договори орендарів за прізвищем, періодом і типом житла",
    description="Таблиці: lease, tenant, property, agent. Фільтри: прізвище орендаря (LIKE), "
                "дата початку договору (діапазон), умебльоване житло (True/False).",
    sql="""
SELECT l.lease_id,
       t.last_name || ' ' || t.first_name         AS "Орендар",
       p.city || ', ' || p.address               AS "Об'єкт",
       p.rooms,
       l.start_date,
       l.end_date,
       l.monthly_rent,
       l.status,
       COALESCE(a.last_name, '— ріелтора видалено —') AS "Ріелтор"
FROM lease AS l
JOIN tenant   AS t ON t.tenant_id = l.tenant_id
JOIN property AS p ON p.property_id = l.property_id
LEFT JOIN agent AS a ON a.agent_id = l.agent_id
WHERE t.last_name LIKE %(last_name)s
  AND l.start_date BETWEEN %(date_from)s AND %(date_to)s
  AND p.is_furnished = %(is_furnished)s
ORDER BY l.start_date DESC, l.lease_id
""",
)

# 2. Обсяг угод агентств: GROUP BY + HAVING, діапазон дат, LIKE за статусом,
#    логічний фільтр та діапазон суми
AGENCY_REVENUE = SearchQuery(
    key="agency_revenue",
    title="Обсяг угод агентств нерухомості за період (GROUP BY / HAVING)",
    description="Таблиці: agent, lease, property. Фільтри: дата початку договору (діапазон), "
                "статус (LIKE), умебльоване житло (True/False), сума місячних плат (діапазон, HAVING).",
    sql="""
SELECT a.agency                               AS "Агентство",
       COUNT(DISTINCT a.agent_id)             AS "Ріелторів",
       COUNT(*)                               AS "Договорів",
       round(AVG(l.monthly_rent), 2)          AS "Середня плата, грн",
       SUM(l.monthly_rent)                    AS "Сума плат, грн/міс"
FROM agent AS a
JOIN lease    AS l ON l.agent_id = a.agent_id
JOIN property AS p ON p.property_id = l.property_id
WHERE l.start_date BETWEEN %(date_from)s AND %(date_to)s
  AND l.status LIKE %(status)s
  AND p.is_furnished = %(is_furnished)s
GROUP BY a.agency
HAVING SUM(l.monthly_rent) BETWEEN %(min_sum)s AND %(max_sum)s
ORDER BY "Сума плат, грн/міс" DESC
""",
)

# 3. Ринок оренди по містах: LIKE за містом, діапазони кімнат і площі,
#    агрегування за містом і кількістю кімнат
CITY_MARKET = SearchQuery(
    key="city_market",
    title="Ринок оренди за містом, кількістю кімнат і площею (GROUP BY / HAVING)",
    description="Таблиці: property, lease. Фільтри: місто (LIKE), кількість кімнат (діапазон), "
                "площа (діапазон), мінімум договорів у групі (HAVING).",
    sql="""
SELECT p.city                                 AS "Місто",
       p.rooms                                AS "Кімнат",
       COUNT(DISTINCT p.property_id)          AS "Об'єктів",
       COUNT(l.lease_id)                      AS "Договорів",
       round(AVG(p.monthly_price), 2)         AS "Ціна оголошення, грн",
       round(AVG(l.monthly_rent), 2)          AS "Ціна в договорі, грн"
FROM property AS p
LEFT JOIN lease AS l ON l.property_id = p.property_id
WHERE p.city LIKE %(city)s
  AND p.rooms BETWEEN %(rooms_from)s AND %(rooms_to)s
  AND p.area BETWEEN %(area_from)s AND %(area_to)s
GROUP BY p.city, p.rooms
HAVING COUNT(l.lease_id) >= %(min_leases)s
ORDER BY p.city, p.rooms
""",
)

QUERIES: dict[str, SearchQuery] = {
    q.key: q for q in (LEASES_BY_TENANT, AGENCY_REVENUE, CITY_MARKET)
}


class SearchRepository:
    def __init__(self, db: Database):
        self.db = db

    def run(self, key: str, params: dict):
        """Повертає (назви стовпців, рядки, час виконання в мс)."""
        query = QUERIES[key]
        return self.db.fetch(query.sql, params, operation="search")
