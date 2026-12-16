"""Параметризовані пошукові запити по кількох таблицях — ORM-версія (ЛР2).

Запити РГР переписано засобами SQLAlchemy Core/ORM: select(), join(),
where(), group_by(), having(), order_by() над ORM-класами. Значення
фільтрів, введені користувачем, потрапляють у запит як зв'язані параметри
(bind parameters) — SQLAlchemy передає їх драйверу окремо від тексту SQL.
Інтерфейс збережено: QUERIES[key].title / .description і
SearchRepository.run(key, params) -> (назви стовпців, рядки, час у мс).
Назви стовпців результату (label) збігаються з SQL-версією РГР.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from sqlalchemy import Select, distinct, func, select
from sqlalchemy.dialects import postgresql

from app.model.database import Database


@dataclass(frozen=True)
class SearchQuery:
    key: str
    title: str
    description: str
    build: Callable[[dict], Select]

    def sql_preview(self, params: dict) -> str:
        """SQL, який SQLAlchemy згенерує для PostgreSQL (для звіту і налагодження)."""
        stmt = self.build(params)
        return str(stmt.compile(dialect=postgresql.dialect()))
from app.model.orm_models import Agent, Lease, Property, Tenant


# 1. Договори орендарів: LIKE за прізвищем + діапазон дат + логічний фільтр
def _leases_by_tenant(p: dict) -> Select:
    return (
        select(
            Lease.lease_id.label("lease_id"),
            (Tenant.last_name + " " + Tenant.first_name).label("Орендар"),
            (Property.city + ", " + Property.address).label("Об'єкт"),
            Property.rooms.label("rooms"),
            Lease.start_date.label("start_date"),
            Lease.end_date.label("end_date"),
            Lease.monthly_rent.label("monthly_rent"),
            Lease.status.label("status"),
            func.coalesce(Agent.last_name, "— ріелтора видалено —").label("Ріелтор"),
        )
        .join(Lease.tenant)
        .join(Lease.property)
        .outerjoin(Lease.agent)
        .where(
            Tenant.last_name.like(p["last_name"]),
            Lease.start_date.between(p["date_from"], p["date_to"]),
            Property.is_furnished == p["is_furnished"],
        )
        .order_by(Lease.start_date.desc(), Lease.lease_id)
    )


# 2. Обсяг угод агентств: GROUP BY + HAVING
def _agency_revenue(p: dict) -> Select:
    total = func.sum(Lease.monthly_rent)
    return (
        select(
            Agent.agency.label("Агентство"),
            func.count(distinct(Agent.agent_id)).label("Ріелторів"),
            func.count().label("Договорів"),
            func.round(func.avg(Lease.monthly_rent), 2).label("Середня плата, грн"),
            total.label("Сума плат, грн/міс"),
        )
        .join(Agent.leases)
        .join(Lease.property)
        .where(
            Lease.start_date.between(p["date_from"], p["date_to"]),
            Lease.status.like(p["status"]),
            Property.is_furnished == p["is_furnished"],
        )
        .group_by(Agent.agency)
        .having(total.between(p["min_sum"], p["max_sum"]))
        .order_by(total.desc())
    )


# 3. Ринок оренди по містах: LEFT JOIN + GROUP BY + HAVING
def _city_market(p: dict) -> Select:
    leases = func.count(Lease.lease_id)
    return (
        select(
            Property.city.label("Місто"),
            Property.rooms.label("Кімнат"),
            func.count(distinct(Property.property_id)).label("Об'єктів"),
            leases.label("Договорів"),
            func.round(func.avg(Property.monthly_price), 2).label("Ціна оголошення, грн"),
            func.round(func.avg(Lease.monthly_rent), 2).label("Ціна в договорі, грн"),
        )
        .outerjoin(Property.leases)
        .where(
            Property.city.like(p["city"]),
            Property.rooms.between(p["rooms_from"], p["rooms_to"]),
            Property.area.between(p["area_from"], p["area_to"]),
        )
        .group_by(Property.city, Property.rooms)
        .having(leases >= p["min_leases"])
        .order_by(Property.city, Property.rooms)
    )


QUERIES: dict[str, SearchQuery] = {q.key: q for q in (
    SearchQuery("leases_by_tenant",
                "Договори орендарів за прізвищем, періодом і типом житла",
                "Таблиці: lease, tenant, property, agent. Фільтри: прізвище орендаря (LIKE), "
                "дата початку договору (діапазон), умебльоване житло (True/False).",
                _leases_by_tenant),
    SearchQuery("agency_revenue",
                "Обсяг угод агентств нерухомості за період (GROUP BY / HAVING)",
                "Таблиці: agent, lease, property. Фільтри: дата початку договору (діапазон), "
                "статус (LIKE), умебльоване житло (True/False), сума місячних плат (діапазон, HAVING).",
                _agency_revenue),
    SearchQuery("city_market",
                "Ринок оренди за містом, кількістю кімнат і площею (GROUP BY / HAVING)",
                "Таблиці: property, lease. Фільтри: місто (LIKE), кількість кімнат (діапазон), "
                "площа (діапазон), мінімум договорів у групі (HAVING).",
                _city_market),
)}


class SearchRepository:
    def __init__(self, db: Database):
        self.db = db

    def run(self, key: str, params: dict):
        """Повертає (назви стовпців, рядки, час виконання в мс)."""
        stmt = QUERIES[key].build(params)
        with self.db.session(operation="search") as s, self.db.timer() as ms:
            result = s.execute(stmt)
            columns = list(result.keys())
            rows = [tuple(r) for r in result.all()]
        return columns, rows, ms[0]
