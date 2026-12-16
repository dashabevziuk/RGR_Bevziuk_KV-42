"""Пакетна генерація псевдовипадкових даних засобами SQL.

Дані генеруються ОДНИМ запитом INSERT ... SELECT ... FROM generate_series(...)
на стороні PostgreSQL (random(), md5(), масиви, unnest/array_agg).
Python лише передає кількість записів параметром %(n)s.

Як забезпечуються обмеження цілісності:
  * PK — IDENTITY-стовпці заповнює сама БД;
  * FK — значення зовнішніх ключів вибираються лише з наявних ключів
    батьківської таблиці: з масиву array_agg(...) для невеликих таблиць
    (agent) або через row_number() + JOIN для великих (landlord, tenant,
    property), тому завжди існують;
  * NOT NULL — кожен стовпець отримує значення;
  * UNIQUE (landlord.phone, tenant.email) — телефон генерується з 10^7
    варіантів на код оператора, до email додається фрагмент md5-хешу,
    а ON CONFLICT DO NOTHING відкидає можливі дублікати;
  * CHECK — діапазони random() підібрано так, щоб значення задовольняли
    обмеження (кімнат 1..4, площа і ціни > 0, застава 0..2 місячні плати,
    дата завершення = дата початку + 6/12/24 місяці, статус — лише з
    дозволеного списку, телефон +380XXXXXXXXX, email name@domain.zone).
"""
from __future__ import annotations

from sqlalchemy import exists, select

from app.model.database import Database
from app.model.errors import DatabaseError
from app.model.orm_models import MODELS

GENERATE_SQL: dict[str, str] = {
    "landlord": """
INSERT INTO landlord (first_name, last_name, phone)
SELECT a.fn[1 + floor(random() * cardinality(a.fn))::int],
       a.ln[1 + floor(random() * cardinality(a.ln))::int],
       '+380' || (ARRAY['50','63','66','67','68','73','93','95','96','97','98','99'])
                 [1 + floor(random() * 12)::int]
              || lpad(floor(random() * 10000000)::int::text, 7, '0')
FROM generate_series(1, %(n)s::int) AS g
CROSS JOIN (SELECT
    ARRAY['Олег','Тетяна','Василь','Наталія','Ігор','Світлана','Микола','Людмила',
          'Віктор','Галина','Андрій','Оксана','Петро','Ольга','Юрій'] AS fn,
    ARRAY['Гнатюк','Савчук','Онищенко','Ковальчук','Мельничук','Бойчук','Гаврилюк',
          'Ткачук','Кравчук','Романюк','Олійник','Стасюк','Демченко','Лук''яненко'] AS ln) AS a
ON CONFLICT (phone) DO NOTHING
""",

    "property": """
INSERT INTO property (landlord_id, city, address, rooms, area, monthly_price, is_furnished)
SELECT s.landlord_id, s.city, s.address, s.rooms, s.area,
       -- ціна залежить від площі та міста; округлена до сотень гривень
       round((s.area * s.k * (220 + random() * 160))::numeric, -2),
       random() < 0.7                                   -- ~70 відсотків умебльовані
FROM (
    SELECT l.landlord_id,
           c.city, c.k,
           'вул. ' || a.streets[1 + floor(random() * cardinality(a.streets))::int]
               || ', ' || (1 + floor(random() * 200))::int
               || ', кв. ' || (1 + floor(random() * 300))::int AS address,
           r.rooms,
           round((14 + r.rooms * 17 + random() * 15)::numeric, 2) AS area
    FROM (SELECT g,
                 1 + floor(random() * lc.n)::int AS l_rn,
                 1 + floor(random() * 6)::int AS c_i,
                 (ARRAY[1,1,1,2,2,2,3,3,4])[1 + floor(random() * 9)::int] AS rooms
          FROM generate_series(1, %(n)s::int) AS g
          CROSS JOIN (SELECT count(*) AS n FROM landlord) AS lc) AS r
    JOIN (SELECT landlord_id, row_number() OVER (ORDER BY landlord_id) AS rn FROM landlord) AS l
         ON l.rn = r.l_rn
    JOIN (VALUES (1, 'Київ', 1.00), (2, 'Київ', 1.00), (3, 'Львів', 0.80),
                 (4, 'Одеса', 0.75), (5, 'Ірпінь', 0.65), (6, 'Дніпро', 0.60)) AS c(i, city, k)
         ON c.i = r.c_i
    CROSS JOIN (SELECT ARRAY['Шевченка','Франка','Лесі Українки','Сагайдачного','Грушевського',
                             'Незалежності','Соборна','Садова','Університетська','Січових Стрільців'] AS streets) AS a
) AS s
""",

    "tenant": """
INSERT INTO tenant (first_name, last_name, email)
SELECT n.fn_ua[s.i], n.ln_ua[s.j],
       n.fn_lat[s.i] || '.' || n.ln_lat[s.j] || '.' || substr(md5(random()::text || s.g::text), 1, 8)
           || '@' || (ARRAY['gmail.com','ukr.net','i.ua','meta.ua','outlook.com'])[1 + floor(random() * 5)::int]
FROM (SELECT g, 1 + floor(random() * 12)::int AS i, 1 + floor(random() * 12)::int AS j
      FROM generate_series(1, %(n)s::int) AS g) AS s
CROSS JOIN (SELECT
    ARRAY['Ольга','Максим','Анна','Богдан','Дарʼя','Ілля','Софія','Артем','Катерина','Денис','Марта','Роман'] AS fn_ua,
    ARRAY['olha','maksym','anna','bohdan','daria','illia','sofiia','artem','kateryna','denys','marta','roman'] AS fn_lat,
    ARRAY['Захарченко','Литвиненко','Кравець','Яковенко','Мазур','Ткаченко','Бондар','Шевчук',
          'Коваль','Руденко','Гончар','Савченко'] AS ln_ua,
    ARRAY['zakharchenko','lytvynenko','kravets','yakovenko','mazur','tkachenko','bondar','shevchuk',
          'koval','rudenko','honchar','savchenko'] AS ln_lat) AS n
ON CONFLICT (email) DO NOTHING
""",

    "agent": """
INSERT INTO agent (first_name, last_name, agency)
SELECT a.fn[1 + floor(random() * cardinality(a.fn))::int],
       a.ln[1 + floor(random() * cardinality(a.ln))::int],
       a.ag[1 + floor(random() * cardinality(a.ag))::int]
FROM generate_series(1, %(n)s::int) AS g
CROSS JOIN (SELECT
    ARRAY['Ірина','Сергій','Юлія','Олександр','Вікторія','Павло','Марина','Тарас'] AS fn,
    ARRAY['Мазур','Павлюк','Гордієнко','Сидоренко','Литвин','Карпенко','Остапчук','Федоренко'] AS ln,
    ARRAY['Rieltor Group','Київ Нерухомість','Львівський дім','Оселя Плюс','Home Agency','Квадратний метр'] AS ag) AS a
""",

    "lease": """
INSERT INTO lease (tenant_id, property_id, agent_id, start_date, end_date, monthly_rent, deposit, status)
SELECT d.tenant_id, d.property_id, d.agent_id, d.start_date, d.end_date, d.rent,
       d.rent * (ARRAY[0, 1, 1, 1, 2])[1 + floor(random() * 5)::int],   -- застава: 0, 1 або 2 місяці
       CASE WHEN random() < 0.08 THEN 'Розірваний'
            WHEN d.end_date < DATE '2026-12-01' THEN 'Завершений'
            ELSE 'Активний' END
FROM (
    SELECT t.tenant_id, p.property_id,
           w.ids[1 + floor(random() * cardinality(w.ids))::int] AS agent_id,
           r.start_date,
           (r.start_date + make_interval(months => r.months))::date AS end_date,
           round((p.monthly_price * (0.90 + random() * 0.15))::numeric, -2) AS rent
    FROM (SELECT 1 + floor(random() * tc.n)::int AS t_rn,
                 1 + floor(random() * pc.n)::int AS p_rn,
                 DATE '2023-01-01' + floor(random() * (DATE '2026-11-30' - DATE '2023-01-01'))::int AS start_date,
                 (ARRAY[6, 12, 12, 12, 24])[1 + floor(random() * 5)::int] AS months
          FROM generate_series(1, %(n)s::int) AS g
          CROSS JOIN (SELECT count(*) AS n FROM tenant)   AS tc
          CROSS JOIN (SELECT count(*) AS n FROM property) AS pc) AS r
    JOIN (SELECT tenant_id, row_number() OVER (ORDER BY tenant_id) AS rn FROM tenant) AS t
         ON t.rn = r.t_rn
    JOIN (SELECT property_id, monthly_price,
                 row_number() OVER (ORDER BY property_id) AS rn FROM property) AS p
         ON p.rn = r.p_rn
    CROSS JOIN (SELECT array_agg(agent_id) AS ids FROM agent) AS w
) AS d
""",
}

# батьківські таблиці, з яких беруться значення FK під час генерації
GEN_PARENTS = {
    "property": ["landlord"],
    "lease": ["tenant", "property", "agent"],
}


class DataGenerator:
    """Пакетна генерація залишається SQL-операцією PostgreSQL (вимога ЛР2).

    Запит INSERT ... SELECT ... generate_series() з РГР виконується без змін
    через з'єднання сесії SQLAlchemy (exec_driver_sql), а не поелементним
    створенням ORM-об'єктів.
    """

    def __init__(self, db: Database):
        self.db = db

    def _check_parents(self, table_name: str) -> None:
        """Перевірити, що батьківські таблиці не порожні (інакше FK не заповнити)."""
        with self.db.session() as s:
            for parent in GEN_PARENTS.get(table_name, []):
                model = MODELS[parent]
                if not s.scalar(select(exists().select_from(model))):
                    raise DatabaseError(
                        f"Неможливо згенерувати дані для «{table_name}»: таблиця "
                        f"«{parent}» порожня. Спочатку заповніть її.")

    def generate(self, table_name: str, n: int) -> tuple[int, float]:
        """Згенерувати n рядків. Повертає (фактично вставлено, час у мс)."""
        if table_name not in GENERATE_SQL:
            raise DatabaseError(f"Для таблиці «{table_name}» генерацію не передбачено.")
        self._check_parents(table_name)
        with self.db.session(operation="generate") as s, self.db.timer() as ms:
            result = s.connection().exec_driver_sql(GENERATE_SQL[table_name], {"n": n})
            inserted = result.rowcount
        return inserted, ms[0]

    @staticmethod
    def sql_for(table_name: str) -> str:
        return GENERATE_SQL[table_name].strip()


__all__ = ["DataGenerator", "GENERATE_SQL"]
