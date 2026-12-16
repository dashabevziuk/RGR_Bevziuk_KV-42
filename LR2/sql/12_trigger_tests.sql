-- =====================================================================
-- ЛР2, варіант 1: сценарії перевірки тригера trg_lease_rules
-- Запуск: psql -d rental -f sql/12_trigger_tests.sql
-- (або по одному блоку в Query Tool pgAdmin 4)
-- Помилки в сценаріях 2–5 очікувані: вони показують, як тригер
-- відхиляє операцію.
-- =====================================================================

-- Підготовка: новий об'єкт, який ще не здавали
INSERT INTO property (landlord_id, city, address, rooms, area, monthly_price, is_furnished)
VALUES (1, 'Київ', 'вул. Тестова, 1, кв. 1', 2, 55.00, 18000.00, true);

SELECT property_id, city, monthly_price FROM property WHERE property_id = (SELECT max(property_id) FROM property);

-- ---------------------------------------------------------------------
-- Сценарій 1 (INSERT, нормалізація): плату не вказано — тригер підставляє
-- ціну оголошення; договір у минулому отримує статус «Завершений».
-- ---------------------------------------------------------------------
INSERT INTO lease (tenant_id, property_id, agent_id, start_date, end_date, monthly_rent, deposit)
VALUES (2, (SELECT max(property_id) FROM property), 1, DATE '2025-01-01', DATE '2025-12-31', NULL, 18000),
       (3, (SELECT max(property_id) FROM property), 2, DATE '2026-12-15', DATE '2027-12-14', NULL, 18000);

SELECT lease_id, tenant_id, start_date, end_date, monthly_rent, status
FROM lease WHERE property_id = (SELECT max(property_id) FROM property) ORDER BY lease_id;

-- ---------------------------------------------------------------------
-- Сценарій 2 (INSERT, курсорний цикл): той самий об'єкт на період, що
-- перетинається з активним договором, — вставку відхилено.
-- ---------------------------------------------------------------------
INSERT INTO lease (tenant_id, property_id, agent_id, start_date, end_date, monthly_rent)
VALUES (4, (SELECT max(property_id) FROM property), 1, DATE '2027-06-01', DATE '2028-05-31', 18500);

-- ---------------------------------------------------------------------
-- Сценарій 3 (INSERT, виняткова ситуація): неіснуючий об'єкт — виняток
-- NO_DATA_FOUND перехоплено в блоці EXCEPTION.
-- ---------------------------------------------------------------------
INSERT INTO lease (tenant_id, property_id, agent_id, start_date, end_date, monthly_rent)
VALUES (4, 999999, 1, DATE '2027-01-01', DATE '2027-12-31', 15000);

-- ---------------------------------------------------------------------
-- Сценарій 4 (INSERT, гранична ситуація): плата 30 000 грн при ціні
-- оголошення 18 000 грн (+67 %) — вставку відхилено.
-- ---------------------------------------------------------------------
INSERT INTO lease (tenant_id, property_id, agent_id, start_date, end_date, monthly_rent)
VALUES (4, (SELECT max(property_id) FROM property), 1, DATE '2028-01-01', DATE '2028-12-31', 30000);

-- ---------------------------------------------------------------------
-- Сценарій 5 (DELETE): чинний активний договір видалити не можна,
-- завершений — можна.
-- ---------------------------------------------------------------------
DELETE FROM lease
WHERE property_id = (SELECT max(property_id) FROM property) AND status = 'Активний';

DELETE FROM lease
WHERE property_id = (SELECT max(property_id) FROM property) AND status = 'Завершений';

SELECT lease_id, tenant_id, start_date, end_date, monthly_rent, status
FROM lease WHERE property_id = (SELECT max(property_id) FROM property) ORDER BY lease_id;

-- Розірвання договору і подальше видалення (прибирання тестових даних)
UPDATE lease SET status = 'Розірваний'
WHERE property_id = (SELECT max(property_id) FROM property);
DELETE FROM lease WHERE property_id = (SELECT max(property_id) FROM property);
DELETE FROM property WHERE property_id = (SELECT max(property_id) FROM property);
