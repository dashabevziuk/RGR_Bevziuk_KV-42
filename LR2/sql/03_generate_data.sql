-- Генерація псевдовипадкових даних (ті самі запити, що виконує застосунок,
-- app/model/generator.py). У застосунку кількість передається параметром %(n)s,
-- тут для запуску в pgAdmin 4 підставлено конкретні значення.
-- Порядок виконання: landlord -> property -> tenant -> agent -> lease.

-- ---- landlord: 3000 записів ----
INSERT INTO landlord (first_name, last_name, phone)
SELECT a.fn[1 + floor(random() * cardinality(a.fn))::int],
       a.ln[1 + floor(random() * cardinality(a.ln))::int],
       '+380' || (ARRAY['50','63','66','67','68','73','93','95','96','97','98','99'])
                 [1 + floor(random() * 12)::int]
              || lpad(floor(random() * 10000000)::int::text, 7, '0')
FROM generate_series(1, 3000::int) AS g
CROSS JOIN (SELECT
    ARRAY['Олег','Тетяна','Василь','Наталія','Ігор','Світлана','Микола','Людмила',
          'Віктор','Галина','Андрій','Оксана','Петро','Ольга','Юрій'] AS fn,
    ARRAY['Гнатюк','Савчук','Онищенко','Ковальчук','Мельничук','Бойчук','Гаврилюк',
          'Ткачук','Кравчук','Романюк','Олійник','Стасюк','Демченко','Лук''яненко'] AS ln) AS a
ON CONFLICT (phone) DO NOTHING;

-- ---- property: 15000 записів ----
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
          FROM generate_series(1, 15000::int) AS g
          CROSS JOIN (SELECT count(*) AS n FROM landlord) AS lc) AS r
    JOIN (SELECT landlord_id, row_number() OVER (ORDER BY landlord_id) AS rn FROM landlord) AS l
         ON l.rn = r.l_rn
    JOIN (VALUES (1, 'Київ', 1.00), (2, 'Київ', 1.00), (3, 'Львів', 0.80),
                 (4, 'Одеса', 0.75), (5, 'Ірпінь', 0.65), (6, 'Дніпро', 0.60)) AS c(i, city, k)
         ON c.i = r.c_i
    CROSS JOIN (SELECT ARRAY['Шевченка','Франка','Лесі Українки','Сагайдачного','Грушевського',
                             'Незалежності','Соборна','Садова','Університетська','Січових Стрільців'] AS streets) AS a
) AS s;

-- ---- tenant: 30000 записів ----
INSERT INTO tenant (first_name, last_name, email)
SELECT n.fn_ua[s.i], n.ln_ua[s.j],
       n.fn_lat[s.i] || '.' || n.ln_lat[s.j] || '.' || substr(md5(random()::text || s.g::text), 1, 8)
           || '@' || (ARRAY['gmail.com','ukr.net','i.ua','meta.ua','outlook.com'])[1 + floor(random() * 5)::int]
FROM (SELECT g, 1 + floor(random() * 12)::int AS i, 1 + floor(random() * 12)::int AS j
      FROM generate_series(1, 30000::int) AS g) AS s
CROSS JOIN (SELECT
    ARRAY['Ольга','Максим','Анна','Богдан','Дарʼя','Ілля','Софія','Артем','Катерина','Денис','Марта','Роман'] AS fn_ua,
    ARRAY['olha','maksym','anna','bohdan','daria','illia','sofiia','artem','kateryna','denys','marta','roman'] AS fn_lat,
    ARRAY['Захарченко','Литвиненко','Кравець','Яковенко','Мазур','Ткаченко','Бондар','Шевчук',
          'Коваль','Руденко','Гончар','Савченко'] AS ln_ua,
    ARRAY['zakharchenko','lytvynenko','kravets','yakovenko','mazur','tkachenko','bondar','shevchuk',
          'koval','rudenko','honchar','savchenko'] AS ln_lat) AS n
ON CONFLICT (email) DO NOTHING;

-- ---- agent: 120 записів ----
INSERT INTO agent (first_name, last_name, agency)
SELECT a.fn[1 + floor(random() * cardinality(a.fn))::int],
       a.ln[1 + floor(random() * cardinality(a.ln))::int],
       a.ag[1 + floor(random() * cardinality(a.ag))::int]
FROM generate_series(1, 120::int) AS g
CROSS JOIN (SELECT
    ARRAY['Ірина','Сергій','Юлія','Олександр','Вікторія','Павло','Марина','Тарас'] AS fn,
    ARRAY['Мазур','Павлюк','Гордієнко','Сидоренко','Литвин','Карпенко','Остапчук','Федоренко'] AS ln,
    ARRAY['Rieltor Group','Київ Нерухомість','Львівський дім','Оселя Плюс','Home Agency','Квадратний метр'] AS ag) AS a;

-- ---- lease: 100000 записів ----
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
          FROM generate_series(1, 100000::int) AS g
          CROSS JOIN (SELECT count(*) AS n FROM tenant)   AS tc
          CROSS JOIN (SELECT count(*) AS n FROM property) AS pc) AS r
    JOIN (SELECT tenant_id, row_number() OVER (ORDER BY tenant_id) AS rn FROM tenant) AS t
         ON t.rn = r.t_rn
    JOIN (SELECT property_id, monthly_price,
                 row_number() OVER (ORDER BY property_id) AS rn FROM property) AS p
         ON p.rn = r.p_rn
    CROSS JOIN (SELECT array_agg(agent_id) AS ids FROM agent) AS w
) AS d;

-- Перевірка кількості записів
SELECT 'landlord' AS t, count(*) FROM landlord UNION ALL
SELECT 'property', count(*) FROM property UNION ALL
SELECT 'tenant', count(*) FROM tenant UNION ALL
SELECT 'agent', count(*) FROM agent UNION ALL
SELECT 'lease', count(*) FROM lease;
