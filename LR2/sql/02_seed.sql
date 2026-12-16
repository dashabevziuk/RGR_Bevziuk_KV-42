-- Початкові дані з лабораторної роботи №1.
-- Для об'єктів додано значення нового атрибута is_furnished.

BEGIN;

INSERT INTO public.landlord (landlord_id, first_name, last_name, phone) VALUES
    (1, 'Олег',    'Гнатюк',    '+380671112233'),
    (2, 'Тетяна',  'Савчук',    '+380502223344'),
    (3, 'Василь',  'Онищенко',  '+380933334455');

INSERT INTO public.property (property_id, landlord_id, city, address, rooms, area, monthly_price, is_furnished) VALUES
    (1, 1, 'Київ',  'вул. Січових Стрільців, 21, кв. 14', 1, 38.50, 14000.00, true),
    (2, 1, 'Київ',  'просп. Перемоги, 67, кв. 102',       2, 56.00, 19500.00, true),
    (3, 2, 'Львів', 'вул. Городоцька, 155, кв. 7',        2, 61.30, 16000.00, false),
    (4, 3, 'Київ',  'вул. Драгоманова, 4, кв. 58',        3, 84.20, 25000.00, true),
    (5, 3, 'Ірпінь','вул. Університетська, 2, кв. 33',    1, 41.00, 11000.00, false);

INSERT INTO public.tenant (tenant_id, first_name, last_name, email) VALUES
    (1, 'Ольга',   'Захарченко', 'o.zakharchenko@gmail.com'),
    (2, 'Максим',  'Литвиненко', 'm.lytvynenko@ukr.net'),
    (3, 'Анна',    'Кравець',    'anna.kravets@gmail.com'),
    (4, 'Богдан',  'Яковенко',   'b.yakovenko@i.ua');

INSERT INTO public.agent (agent_id, first_name, last_name, agency) VALUES
    (1, 'Ірина',  'Мазур',   'Rieltor Group'),
    (2, 'Сергій', 'Павлюк',  'Київ Нерухомість'),
    (3, 'Юлія',   'Гордієнко','Rieltor Group');

INSERT INTO public.lease (lease_id, tenant_id, property_id, agent_id, start_date, end_date, monthly_rent, deposit, status) VALUES
    (1, 1, 1, 1, '2025-09-01', '2026-08-31', 14000.00, 14000.00, 'Завершений'),
    (2, 1, 2, 2, '2026-09-01', '2027-08-31', 19000.00, 19000.00, 'Активний'),
    (3, 2, 3, 3, '2026-03-15', '2027-03-14', 16000.00, 16000.00, 'Активний'),
    (4, 3, 4, 2, '2026-10-01', '2027-09-30', 24500.00, 49000.00, 'Активний'),
    (5, 4, 5, 1, '2026-01-10', '2026-07-09', 11000.00, 11000.00, 'Розірваний'),
    (6, 2, 1, 3, '2026-09-15', '2027-09-14', 14500.00, 14500.00, 'Активний');

-- Синхронізуємо лічильники IDENTITY з уже внесеними ключами
SELECT setval(pg_get_serial_sequence('public.landlord', 'landlord_id'), (SELECT max(landlord_id) FROM public.landlord));
SELECT setval(pg_get_serial_sequence('public.property', 'property_id'), (SELECT max(property_id) FROM public.property));
SELECT setval(pg_get_serial_sequence('public.tenant',   'tenant_id'),   (SELECT max(tenant_id)   FROM public.tenant));
SELECT setval(pg_get_serial_sequence('public.agent',    'agent_id'),    (SELECT max(agent_id)    FROM public.agent));
SELECT setval(pg_get_serial_sequence('public.lease',    'lease_id'),    (SELECT max(lease_id)    FROM public.lease));

COMMIT;
