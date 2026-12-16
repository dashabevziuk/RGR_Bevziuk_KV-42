# Лабораторна робота №2. Об’єктно-реляційне відображення, індексація та тригери PostgreSQL

Виконала: Бевзюк Дарʼя Дмитрівна, КВ-42. **Варіант 1**: індекси — B-tree, Hash; тригер — BEFORE INSERT, DELETE.

Звіт (PDF у репозиторії): [report/](report/)

## Короткий опис завдання

На основі бази даних «Оренда житлової нерухомості» і консольного застосунку з РГР:

1. **ORM.** Створено альтернативну реалізацію компонента Model засобами SQLAlchemy 2.x
   (драйвер psycopg 3). Таблиці відображено ORM-класами (Landlord, Property, Tenant, Agent, Lease) з первинними
   й зовнішніми ключами, типами, обмеженнями та зв’язками `relationship()`. Перегляд,
   додавання, редагування, вилучення та пошук виконуються через `Session`, `select()`,
   `add()`, `delete()`, `commit()`/`rollback()`. Назви функцій, параметри, структура
   повернених значень і обробка помилок Model збережені — **Controller і View з РГР
   працюють без змін**. Пакетна генерація 100 000 записів залишилась SQL-операцією PostgreSQL.
2. **Індекси.** B-tree — діапазон дат договорів і складений індекс (property_id, start_date DESC); Hash — індекс за виразом lower(email) для пошуку орендаря за email без урахування регістру. Вимірювання до/після — EXPLAIN (ANALYZE, BUFFERS), 5 повторів, медіана.
3. **Тригер.** `trg_lease_rules` на таблиці lease: нормалізація плати й статусу договору, заборона здавати об'єкт двічі на той самий період, контроль відхилення плати від ціни оголошення, заборона видаляти чинні договори.

## Структура

```
app/
  model/
    orm_models.py    # ORM-класи SQLAlchemy (відображення таблиць і зв'язків)
    database.py      # engine + Session, commit/rollback, переклад помилок
    repository.py    # CRUD через Session/select/add/delete
    search.py        # пошукові запити через select()/join()/group_by()
    generator.py     # пакетна генерація — SQL-операція РГР через сесію
    errors.py        # зрозумілі повідомлення (FK, UNIQUE, CHECK, NOT NULL, тригер)
    schema.py        # метадані таблиць для Controller (з РГР)
  view/              # без змін з РГР
  controller/        # без змін з РГР
sql/
  01_schema.sql, 02_seed.sql, 03_generate_data.sql, 04_search_queries.sql   # з РГР
  10_indexes.sql       # ЛР2: індекси варіанта + запити EXPLAIN (ANALYZE, BUFFERS)
  11_trigger.sql       # ЛР2: тригерна функція PL/pgSQL і CREATE TRIGGER
  12_trigger_tests.sql # ЛР2: сценарії перевірки тригера
tools/
  compare_with_rgr.py  # порівняння результатів пошуку ORM-версії і SQL-версії РГР
  index_benchmark.py   # вимірювання планів до/після створення індексів
  index_cases.py       # етапи та запити дослідження індексів (варіант 1)
results/               # результати вимірювань і плани виконання
report/                # звіт у PDF
```

## Запуск

```bash
pip install -r requirements.txt
# .env: DB_HOST, DB_PORT, DB_NAME=rental, DB_USER, DB_PASSWORD (див. .env.example)
psql -U postgres -d rental -f sql/01_schema.sql -f sql/02_seed.sql
python main.py                      # пункт 5 меню — генерація даних (100 000 записів)
python -m tools.compare_with_rgr    # узгодженість ORM-версії з SQL-версією РГР
python -m tools.index_benchmark     # дослідження індексів (змінює індекси в БД!)
psql -U postgres -d rental -f sql/11_trigger.sql
psql -U postgres -d rental -f sql/12_trigger_tests.sql
```

Версії, на яких виконано вимірювання: PostgreSQL 18, Python 3.13, SQLAlchemy 2.1, psycopg 3.3.
