-- =====================================================================
-- ЛР2, варіант 1: індекси B-tree та Hash (база даних РГР «Оренда житлової нерухомості»)
-- Вимірювання виконує tools/index_benchmark.py (EXPLAIN (ANALYZE, BUFFERS),
-- 5 повторів, медіана); результати — results/index_benchmark.md.
-- =====================================================================

-- Прибираємо індекси (у т. ч. B-tree з РГР на тих самих стовпцях) для чистого порівняння
DROP INDEX IF EXISTS idx_lease_property_start;
DROP INDEX IF EXISTS idx_lease_start_btree;
DROP INDEX IF EXISTS idx_tenant_email_hash;
DROP INDEX IF EXISTS idx_lease_start;
DROP INDEX IF EXISTS idx_lease_property;

-- B-tree: діапазон дат і складений індекс «об'єкт + дата початку (DESC)»
CREATE INDEX idx_lease_start_btree ON lease USING btree (start_date);
CREATE INDEX idx_lease_property_start ON lease USING btree (property_id, start_date DESC);

-- Hash: індекс за виразом lower(email) — пошук орендаря за email без урахування регістру (лише рівність)
CREATE INDEX idx_tenant_email_hash ON tenant USING hash (lower(email));

ANALYZE;

-- Q1_hash_email: Hash: орендар за email без урахування регістру та його договори (рівність, JOIN, ORDER BY)
EXPLAIN (ANALYZE, BUFFERS)
SELECT t.tenant_id, t.last_name, t.first_name, l.lease_id, l.start_date, l.end_date,
       l.monthly_rent, l.status
FROM tenant t
LEFT JOIN lease l ON l.tenant_id = t.tenant_id
WHERE lower(t.email) = lower('O.Zakharchenko@Gmail.com')
ORDER BY l.start_date DESC;

-- Q2_btree_history: B-tree (складений): 5 останніх договорів об'єкта (рівність + сортування + LIMIT)
EXPLAIN (ANALYZE, BUFFERS)
SELECT l.lease_id, l.start_date, l.end_date, l.monthly_rent, l.status, t.last_name
FROM lease l JOIN tenant t ON t.tenant_id = l.tenant_id
WHERE l.property_id = 4321
ORDER BY l.start_date DESC
LIMIT 5;

-- Q3_btree_range: B-tree: договори І кварталу 2025 р. по місяцях (діапазон, GROUP BY, агрегування)
EXPLAIN (ANALYZE, BUFFERS)
SELECT date_trunc('month', l.start_date)::date AS month, count(*) AS leases,
       round(avg(l.monthly_rent), 2) AS avg_rent, sum(l.deposit) AS deposits
FROM lease l
WHERE l.start_date BETWEEN DATE '2025-01-01' AND DATE '2025-03-31'
GROUP BY 1
ORDER BY 1;

-- Q4_hash_nowin: Hash без виграшу: пошук за префіксом email (LIKE) — хеш підтримує лише рівність
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*) FROM tenant WHERE lower(email) LIKE 'olha.%';

-- Q5_btree_nowin: B-tree без виграшу: широкий діапазон дат (≈90 % таблиці), агрегування за статусом
EXPLAIN (ANALYZE, BUFFERS)
SELECT l.status, count(*) AS leases, round(avg(l.monthly_rent), 2) AS avg_rent
FROM lease l
WHERE l.start_date BETWEEN DATE '2023-03-01' AND DATE '2026-11-30'
GROUP BY l.status
ORDER BY leases DESC;
