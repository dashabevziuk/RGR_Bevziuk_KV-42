"""ORM-класи SQLAlchemy 2.x для бази даних «Оренда житлової нерухомості».

Кожен клас відображає таблицю, створену скриптом sql/01_schema.sql (РГР):
ті самі назви таблиць і стовпців, типи, первинні та зовнішні ключі,
UNIQUE/CHECK-обмеження та дії ON DELETE. Схема бази вже існує, тому
metadata.create_all() не викликається — класи лише описують її для ORM.

Зв'язки relationship():
  Landlord 1:M Property  (Landlord.properties / Property.landlord), ON DELETE CASCADE
  Tenant   1:M Lease     (Tenant.leases / Lease.tenant),            ON DELETE RESTRICT
  Property 1:M Lease     (Property.leases / Lease.property),        ON DELETE RESTRICT
  Agent    1:M Lease     (Agent.leases / Lease.agent),              ON DELETE SET NULL
  Lease — асоціативний об'єкт тернарного зв'язку «Договір оренди»
  Tenant M:M Property    (Tenant.properties / Property.tenants, через lease, лише читання)

Дії при видаленні виконує PostgreSQL, тому в relationship() вказано
passive_deletes: ORM не завантажує дочірні рядки і не змінює їх сам.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, ForeignKey, Identity, Integer, Numeric, String,
    UniqueConstraint, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Landlord(Base):
    __tablename__ = "landlord"
    __table_args__ = (
        UniqueConstraint("phone", name="landlord_phone_key"),
        CheckConstraint("phone ~ '^\\+380[0-9]{9}$'", name="chk_landlord_phone"),
        CheckConstraint("length(trim(first_name)) > 0 AND length(trim(last_name)) > 0",
                        name="chk_landlord_names"),
    )

    landlord_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    first_name: Mapped[str] = mapped_column(String(30))
    last_name: Mapped[str] = mapped_column(String(30))
    phone: Mapped[str] = mapped_column(String(20))

    # ON DELETE CASCADE: об'єкти видаляються разом із власником
    properties: Mapped[list["Property"]] = relationship(
        back_populates="landlord", cascade="all, delete-orphan", passive_deletes=True)

    def __repr__(self) -> str:
        return f"Landlord({self.landlord_id}, {self.last_name} {self.first_name})"


class Property(Base):
    __tablename__ = "property"
    __table_args__ = (
        CheckConstraint("rooms BETWEEN 1 AND 10", name="chk_property_rooms"),
        CheckConstraint("area > 0", name="chk_property_area"),
        CheckConstraint("monthly_price > 0", name="chk_property_price"),
    )

    property_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    landlord_id: Mapped[int] = mapped_column(
        ForeignKey("landlord.landlord_id", name="property_landlord_fkey",
                   onupdate="CASCADE", ondelete="CASCADE"))
    city: Mapped[str] = mapped_column(String(40))
    address: Mapped[str] = mapped_column(String(100))
    rooms: Mapped[int] = mapped_column(Integer)
    area: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    monthly_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    is_furnished: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))

    landlord: Mapped[Landlord] = relationship(back_populates="properties")
    # ON DELETE RESTRICT: об'єкт, який уже здавали, видалити не можна
    leases: Mapped[list["Lease"]] = relationship(back_populates="property", passive_deletes="all")
    tenants: Mapped[list["Tenant"]] = relationship(
        secondary="lease", back_populates="properties", viewonly=True)


class Tenant(Base):
    __tablename__ = "tenant"
    __table_args__ = (
        UniqueConstraint("email", name="tenant_email_key"),
        CheckConstraint("email LIKE '_%@_%._%'", name="chk_tenant_email"),
        CheckConstraint("length(trim(first_name)) > 0 AND length(trim(last_name)) > 0",
                        name="chk_tenant_names"),
    )

    tenant_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    first_name: Mapped[str] = mapped_column(String(30))
    last_name: Mapped[str] = mapped_column(String(30))
    email: Mapped[str] = mapped_column(String(60))

    leases: Mapped[list["Lease"]] = relationship(back_populates="tenant", passive_deletes="all")
    properties: Mapped[list[Property]] = relationship(
        secondary="lease", back_populates="tenants", viewonly=True)


class Agent(Base):
    __tablename__ = "agent"
    __table_args__ = (
        CheckConstraint("length(trim(first_name)) > 0 AND length(trim(last_name)) > 0",
                        name="chk_agent_names"),
    )

    agent_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    first_name: Mapped[str] = mapped_column(String(30))
    last_name: Mapped[str] = mapped_column(String(30))
    agency: Mapped[str] = mapped_column(String(60))

    # ON DELETE SET NULL: договори зберігаються, agent_id стає NULL
    leases: Mapped[list["Lease"]] = relationship(back_populates="agent", passive_deletes=True)


class Lease(Base):
    """Тернарний зв'язок «Договір оренди»: орендар + об'єкт + ріелтор."""
    __tablename__ = "lease"
    __table_args__ = (
        CheckConstraint("end_date > start_date", name="chk_lease_dates"),
        CheckConstraint("monthly_rent > 0", name="chk_lease_rent"),
        CheckConstraint("deposit >= 0", name="chk_lease_deposit"),
        CheckConstraint("status IN ('Активний','Завершений','Розірваний')", name="chk_lease_status"),
    )

    lease_id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenant.tenant_id", name="lease_tenant_fkey",
                   onupdate="CASCADE", ondelete="RESTRICT"))
    property_id: Mapped[int] = mapped_column(
        ForeignKey("property.property_id", name="lease_property_fkey",
                   onupdate="CASCADE", ondelete="RESTRICT"))
    agent_id: Mapped[int | None] = mapped_column(
        ForeignKey("agent.agent_id", name="lease_agent_fkey",
                   onupdate="CASCADE", ondelete="SET NULL"))
    start_date: Mapped[dt.date] = mapped_column(Date, server_default=text("CURRENT_DATE"))
    end_date: Mapped[dt.date] = mapped_column(Date)
    monthly_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    deposit: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default=text("0"))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'Активний'"))

    tenant: Mapped[Tenant] = relationship(back_populates="leases")
    property: Mapped[Property] = relationship(back_populates="leases")
    agent: Mapped[Agent | None] = relationship(back_populates="leases")


# Відповідність «назва таблиці БД -> ORM-клас» для Model (repository, search, generator)
MODELS = {
    "landlord": Landlord,
    "property": Property,
    "tenant": Tenant,
    "agent": Agent,
    "lease": Lease,
}
