"""Варіант 1: індекси B-tree та Hash — етапи і запити для tools/index_benchmark.py."""

REPEATS = 5

DROP_ALL = [
    'DROP INDEX IF EXISTS idx_lease_property_start',
    'DROP INDEX IF EXISTS idx_lease_start_btree',
    'DROP INDEX IF EXISTS idx_tenant_email_hash',
    'DROP INDEX IF EXISTS idx_lease_start',         # B-tree з РГР — прибираємо для чистого порівняння
    'DROP INDEX IF EXISTS idx_lease_property',      # B-tree з РГР
]
CREATE_BTREE = [
    'CREATE INDEX idx_lease_start_btree ON lease USING btree (start_date)',
    'CREATE INDEX idx_lease_property_start ON lease USING btree (property_id, start_date DESC)',
]
CREATE_HASH = [
    'CREATE INDEX idx_tenant_email_hash ON tenant USING hash (lower(email))',
]

STAGES = [
    {"key": "s0", "title": "без індексів (базовий стан, дані РГР)",
     "setup": DROP_ALL + ['ANALYZE lease', 'ANALYZE tenant', 'ANALYZE property']},
    {"key": "s1", "title": "з індексами B-tree та Hash",
     "setup": CREATE_BTREE + CREATE_HASH + ['ANALYZE lease', 'ANALYZE tenant']},
]

QUERIES = [
    {"key": "Q1_hash_email", "stages": ["s0", "s1"],
     "title": "Hash: орендар за email без урахування регістру та його договори (рівність, JOIN, ORDER BY)",
     "sql": """
SELECT t.tenant_id, t.last_name, t.first_name, l.lease_id, l.start_date, l.end_date,
       l.monthly_rent, l.status
FROM tenant t
LEFT JOIN lease l ON l.tenant_id = t.tenant_id
WHERE lower(t.email) = lower('O.Zakharchenko@Gmail.com')
ORDER BY l.start_date DESC
"""},
    {"key": "Q2_btree_history", "stages": ["s0", "s1"],
     "title": "B-tree (складений): 5 останніх договорів об'єкта (рівність + сортування + LIMIT)",
     "sql": """
SELECT l.lease_id, l.start_date, l.end_date, l.monthly_rent, l.status, t.last_name
FROM lease l JOIN tenant t ON t.tenant_id = l.tenant_id
WHERE l.property_id = 4321
ORDER BY l.start_date DESC
LIMIT 5
"""},
    {"key": "Q3_btree_range", "stages": ["s0", "s1"],
     "title": "B-tree: договори І кварталу 2025 р. по місяцях (діапазон, GROUP BY, агрегування)",
     "sql": """
SELECT date_trunc('month', l.start_date)::date AS month, count(*) AS leases,
       round(avg(l.monthly_rent), 2) AS avg_rent, sum(l.deposit) AS deposits
FROM lease l
WHERE l.start_date BETWEEN DATE '2025-01-01' AND DATE '2025-03-31'
GROUP BY 1
ORDER BY 1
"""},
    {"key": "Q4_hash_nowin", "stages": ["s0", "s1"],
     "title": "Hash без виграшу: пошук за префіксом email (LIKE) — хеш підтримує лише рівність",
     "sql": """
SELECT count(*) FROM tenant WHERE lower(email) LIKE 'olha.%'
"""},
    {"key": "Q5_btree_nowin", "stages": ["s0", "s1"],
     "title": "B-tree без виграшу: широкий діапазон дат (≈90 % таблиці), агрегування за статусом",
     "sql": """
SELECT l.status, count(*) AS leases, round(avg(l.monthly_rent), 2) AS avg_rent
FROM lease l
WHERE l.start_date BETWEEN DATE '2023-03-01' AND DATE '2026-11-30'
GROUP BY l.status
ORDER BY leases DESC
"""},
]

INFO = [
    """SELECT indexrelid::regclass AS index_name, am.amname AS type,
       pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_am am ON am.oid = c.relam
WHERE indrelid IN ('lease'::regclass, 'tenant'::regclass) ORDER BY 1""",
    """SELECT relname, reltuples::bigint AS rows, pg_size_pretty(pg_relation_size(oid)) AS size
FROM pg_class WHERE relname IN ('lease', 'tenant', 'property') ORDER BY 1""",
]
