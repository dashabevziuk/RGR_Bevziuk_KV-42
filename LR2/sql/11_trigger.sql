-- =====================================================================
-- ЛР2, варіант 1: тригер BEFORE INSERT, DELETE на таблиці lease
--
-- Правило предметної області «коректність договорів оренди»:
-- INSERT:
--   * об'єкт договору шукається запитом SELECT ... INTO STRICT; якщо його
--     немає, виняток NO_DATA_FOUND перехоплюється в блоці EXCEPTION і
--     замінюється зрозумілим повідомленням (BEFORE-тригер спрацьовує
--     раніше за перевірку FOREIGN KEY);
--   * нормалізація: якщо орендну плату не вказано (NULL), підставляється
--     ціна оголошення об'єкта; договір, що вже закінчився, отримує статус
--     «Завершений» (BEFORE-тригер змінює NEW до запису рядка);
--   * погоджена плата не може відрізнятися від ціни оголошення більш ніж
--     на 50 % (захист від помилок введення);
--   * один об'єкт не можна здати двом орендарям одночасно: активні
--     договори цього об'єкта перевіряються в циклі з курсором на
--     перетин періодів оренди.
-- DELETE:
--   * чинний активний договір видаляти заборонено — його потрібно спершу
--     розірвати (статус «Розірваний»); інші договори видаляються.
-- =====================================================================

CREATE OR REPLACE FUNCTION public.trg_lease_rules()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    -- курсор із параметром: активні договори того самого об'єкта
    cur_active CURSOR (p_property integer) FOR
        SELECT l.lease_id, l.start_date, l.end_date, t.last_name
        FROM lease AS l
        JOIN tenant AS t ON t.tenant_id = l.tenant_id
        WHERE l.property_id = p_property AND l.status = 'Активний'
        ORDER BY l.start_date;
    rec       record;
    v_price   numeric(10, 2);
    v_city    varchar(40);
    v_checked integer := 0;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status = 'Активний' AND OLD.end_date >= CURRENT_DATE THEN
            RAISE EXCEPTION 'Договір №% ще чинний (до %) — видаляти його не можна; спершу розірвіть договір (статус «Розірваний»).',
                OLD.lease_id, to_char(OLD.end_date, 'DD.MM.YYYY');
        END IF;
        RETURN OLD;                                        -- дозволити видалення
    END IF;

    -- INSERT -----------------------------------------------------------
    BEGIN
        SELECT p.monthly_price, p.city INTO STRICT v_price, v_city
        FROM property AS p WHERE p.property_id = NEW.property_id;
    EXCEPTION
        WHEN no_data_found THEN
            RAISE EXCEPTION 'Житлового об''єкта №% не існує — договір оренди укласти неможливо.', NEW.property_id;
    END;

    IF NEW.monthly_rent IS NULL THEN
        NEW.monthly_rent := v_price;                       -- нормалізація: ціна оголошення
    ELSIF NEW.monthly_rent > v_price * 1.5 OR NEW.monthly_rent < v_price * 0.5 THEN
        RAISE EXCEPTION 'Орендна плата % грн відрізняється від ціни оголошення об''єкта №% (% грн) більш ніж на 50 %%.',
            NEW.monthly_rent, NEW.property_id, v_price;
    END IF;

    NEW.status := CASE
        WHEN NEW.status = 'Розірваний'   THEN 'Розірваний'
        WHEN NEW.end_date < CURRENT_DATE THEN 'Завершений'  -- нормалізація статусу за датою
        ELSE 'Активний'
    END;

    IF NEW.status = 'Активний' THEN
        OPEN cur_active(NEW.property_id);
        LOOP
            FETCH cur_active INTO rec;
            EXIT WHEN NOT FOUND;
            v_checked := v_checked + 1;
            IF daterange(rec.start_date, rec.end_date, '[]') && daterange(NEW.start_date, NEW.end_date, '[]') THEN
                CLOSE cur_active;
                RAISE EXCEPTION 'Об''єкт №% (%) уже здано за договором №% (орендар %, % — %): періоди оренди перетинаються.',
                    NEW.property_id, v_city, rec.lease_id, rec.last_name,
                    to_char(rec.start_date, 'DD.MM.YYYY'), to_char(rec.end_date, 'DD.MM.YYYY');
            END IF;
        END LOOP;
        CLOSE cur_active;
    END IF;

    RAISE NOTICE 'Договір для об''єкта №%: плата % грн, статус «%», перевірено активних договорів — %.',
        NEW.property_id, NEW.monthly_rent, NEW.status, v_checked;
    RETURN NEW;                                            -- записати нормалізований NEW
END;
$$;

DROP TRIGGER IF EXISTS trg_lease_rules ON public.lease;

CREATE TRIGGER trg_lease_rules
    BEFORE INSERT OR DELETE ON public.lease
    FOR EACH ROW
    EXECUTE FUNCTION public.trg_lease_rules();
