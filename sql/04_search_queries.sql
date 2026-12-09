-- Пошукові запити (app/model/search.py) з прикладами значень параметрів.
-- У застосунку замість літералів стоять параметри psycopg %(name)s,
-- значення яких передаються драйвером окремо від тексту SQL.

-- 1. Договори орендарів за прізвищем, періодом і типом житла
-- Таблиці: lease, tenant, property, agent. Фільтри: прізвище орендаря (LIKE), дата початку договору (діапазон), умебльоване житло (True/False).
-- Параметри: last_name = 'Кра%', date_from = '2025-01-01', date_to = '2025-06-30', is_furnished = True
EXPLAIN ANALYZE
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
WHERE t.last_name LIKE 'Кра%'
  AND l.start_date BETWEEN '2025-01-01' AND '2025-06-30'
  AND p.is_furnished = TRUE
ORDER BY l.start_date DESC, l.lease_id;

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
WHERE t.last_name LIKE 'Кра%'
  AND l.start_date BETWEEN '2025-01-01' AND '2025-06-30'
  AND p.is_furnished = TRUE
ORDER BY l.start_date DESC, l.lease_id;

-- 2. Обсяг угод агентств нерухомості за період (GROUP BY / HAVING)
-- Таблиці: agent, lease, property. Фільтри: дата початку договору (діапазон), статус (LIKE), умебльоване житло (True/False), сума місячних плат (діапазон, HAVING).
-- Параметри: date_from = '2025-01-01', date_to = '2025-12-31', status = '%', is_furnished = True, min_sum = 0, max_sum = 999999999
EXPLAIN ANALYZE
SELECT a.agency                               AS "Агентство",
       COUNT(DISTINCT a.agent_id)             AS "Ріелторів",
       COUNT(*)                               AS "Договорів",
       round(AVG(l.monthly_rent), 2)          AS "Середня плата, грн",
       SUM(l.monthly_rent)                    AS "Сума плат, грн/міс"
FROM agent AS a
JOIN lease    AS l ON l.agent_id = a.agent_id
JOIN property AS p ON p.property_id = l.property_id
WHERE l.start_date BETWEEN '2025-01-01' AND '2025-12-31'
  AND l.status LIKE '%'
  AND p.is_furnished = TRUE
GROUP BY a.agency
HAVING SUM(l.monthly_rent) BETWEEN 0 AND 999999999
ORDER BY "Сума плат, грн/міс" DESC;

SELECT a.agency                               AS "Агентство",
       COUNT(DISTINCT a.agent_id)             AS "Ріелторів",
       COUNT(*)                               AS "Договорів",
       round(AVG(l.monthly_rent), 2)          AS "Середня плата, грн",
       SUM(l.monthly_rent)                    AS "Сума плат, грн/міс"
FROM agent AS a
JOIN lease    AS l ON l.agent_id = a.agent_id
JOIN property AS p ON p.property_id = l.property_id
WHERE l.start_date BETWEEN '2025-01-01' AND '2025-12-31'
  AND l.status LIKE '%'
  AND p.is_furnished = TRUE
GROUP BY a.agency
HAVING SUM(l.monthly_rent) BETWEEN 0 AND 999999999
ORDER BY "Сума плат, грн/міс" DESC;

-- 3. Ринок оренди за містом, кількістю кімнат і площею (GROUP BY / HAVING)
-- Таблиці: property, lease. Фільтри: місто (LIKE), кількість кімнат (діапазон), площа (діапазон), мінімум договорів у групі (HAVING).
-- Параметри: city = '%', rooms_from = 1, rooms_to = 2, area_from = 30, area_to = 70, min_leases = 1
EXPLAIN ANALYZE
SELECT p.city                                 AS "Місто",
       p.rooms                                AS "Кімнат",
       COUNT(DISTINCT p.property_id)          AS "Об'єктів",
       COUNT(l.lease_id)                      AS "Договорів",
       round(AVG(p.monthly_price), 2)         AS "Ціна оголошення, грн",
       round(AVG(l.monthly_rent), 2)          AS "Ціна в договорі, грн"
FROM property AS p
LEFT JOIN lease AS l ON l.property_id = p.property_id
WHERE p.city LIKE '%'
  AND p.rooms BETWEEN 1 AND 2
  AND p.area BETWEEN 30 AND 70
GROUP BY p.city, p.rooms
HAVING COUNT(l.lease_id) >= 1
ORDER BY p.city, p.rooms;

SELECT p.city                                 AS "Місто",
       p.rooms                                AS "Кімнат",
       COUNT(DISTINCT p.property_id)          AS "Об'єктів",
       COUNT(l.lease_id)                      AS "Договорів",
       round(AVG(p.monthly_price), 2)         AS "Ціна оголошення, грн",
       round(AVG(l.monthly_rent), 2)          AS "Ціна в договорі, грн"
FROM property AS p
LEFT JOIN lease AS l ON l.property_id = p.property_id
WHERE p.city LIKE '%'
  AND p.rooms BETWEEN 1 AND 2
  AND p.area BETWEEN 30 AND 70
GROUP BY p.city, p.rooms
HAVING COUNT(l.lease_id) >= 1
ORDER BY p.city, p.rooms;
