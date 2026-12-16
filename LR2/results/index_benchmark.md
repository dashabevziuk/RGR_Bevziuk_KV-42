# Результати вимірювань індексів

## Етап: без індексів (базовий стан, дані РГР)

| Запит | Медіана, мс | Буферів | Вузли плану |
|---|---|---|---|
| Q1_hash_email | 8.075 | 356 | Seq Scan, Index Scan (idx_lease_tenant) |
| Q2_btree_history | 3.239 | 1091 | Seq Scan, Index Scan (tenant_pkey) |
| Q3_btree_range | 6.377 | 1079 | Seq Scan |
| Q4_hash_nowin | 8.407 | 353 | Seq Scan |
| Q5_btree_nowin | 19.111 | 1079 | Seq Scan |

## Етап: з індексами B-tree та Hash

| Запит | Медіана, мс | Буферів | Вузли плану |
|---|---|---|---|
| Q1_hash_email | 0.013 | 5 | Index Scan (idx_tenant_email_hash), Index Scan (idx_lease_tenant) |
| Q2_btree_history | 0.011 | 18 | Index Scan (idx_lease_property_start), Index Scan (tenant_pkey) |
| Q3_btree_range | 3.096 | 1083 | Bitmap Heap Scan, Bitmap Index Scan (idx_lease_start_btree) |
| Q4_hash_nowin | 8.609 | 353 | Seq Scan |
| Q5_btree_nowin | 19.560 | 1079 | Seq Scan |

```
SELECT indexrelid::regclass AS index_name, am.amname AS type,
       pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_am am ON am.oid = c.relam
WHERE indrelid IN ('lease'::regclass, 'tenant'::regclass) ORDER BY 1
index_name | type | size
tenant_pkey | btree | 672 kB
tenant_email_key | btree | 2248 kB
lease_pkey | btree | 2208 kB
idx_lease_tenant | btree | 1384 kB
idx_lease_agent | btree | 1000 kB
idx_tenant_last_name | btree | 224 kB
idx_lease_start_btree | btree | 696 kB
idx_lease_property_start | btree | 2208 kB
idx_tenant_email_hash | hash | 1040 kB
```

```
SELECT relname, reltuples::bigint AS rows, pg_size_pretty(pg_relation_size(oid)) AS size
FROM pg_class WHERE relname IN ('lease', 'tenant', 'property') ORDER BY 1
relname | rows | size
lease | 100007 | 8632 kB
property | 15005 | 1720 kB
tenant | 30005 | 2824 kB
```
