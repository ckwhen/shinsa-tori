-- 級併入無指定入口，並補上漏解析的入口段位。只更動 ranks_shinsas
--   刪除：愛知 36 列「級」（這 36 筆審查都已有「無指定」）
--   新增：大阪 2027-02-14 初段、弐段、参段；石川 2026-04-19 無指定、初段
-- 以名稱＋地點＋日期定位；任何數量不符就整批取消。已套用過時不做任何變更，可重複執行。
-- 必須先合併新版段位解析程式；執行後不可再用舊程式，否則「級」會寫回來。
-- 執行：psql -X -v ON_ERROR_STOP=1 -f 002_merge_kyu_into_mushitei.sql

BEGIN;

LOCK TABLE ranks_shinsas IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE rank_changes (
    action TEXT, code TEXT, name TEXT, location TEXT, start_at TIMESTAMP
) ON COMMIT DROP;

INSERT INTO rank_changes
SELECT 'delete', 'kyo', v.name, v.location, v.start_at::timestamp
FROM (VALUES
    ('第1回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2025-04-13'),
    ('第2回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-05-18'),
    ('第3回地方審査会(豊川市)', '豊川市武道館弓道場', '2025-06-15'),
    ('第4回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-07-20'),
    ('第1回高校生講習会審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-08-06'),
    ('第1回高校生講習会審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-08-07'),
    ('第5回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2025-08-10'),
    ('第6回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-09-14'),
    ('第7回地方審査会(岡崎市)', '岡崎中央総合公園弓道場', '2025-10-12'),
    ('第8回地方審査会(豊川市)', '豊川市武道館弓道場', '2025-11-09'),
    ('第2回高校生講習会審査会(各地)', '各地弓道場', '2025-12-06'),
    ('第2回高校生講習会審査会(各地)', '各地弓道場', '2025-12-07'),
    ('第9回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-12-14'),
    ('第10回地方審査会(岡崎市)', '岡崎中央総合公園弓道場', '2026-01-11'),
    ('第11回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2026-02-15'),
    ('第12回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2026-03-08'),
    ('第3回高校生講習会審査会(各地)', '各地弓道場', '2026-03-14'),
    ('第3回高校生講習会審査会(各地)', '各地弓道場', '2026-03-15'),
    ('第1回地方審査会(津島市)', '津島市錬成館弓道場', '2026-04-12'),
    ('第2回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2026-05-17'),
    ('第3回地方審査会(豊川市)', '豊川市武道館弓道場', '2026-06-14'),
    ('第4回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-07-19'),
    ('第1回高校生講習会審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-08-05'),
    ('第1回高校生講習会審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-08-06'),
    ('第5回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-08-09'),
    ('第6回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-09-13'),
    ('第7回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-10-11'),
    ('第8回地方審査会(豊川市)', '豊川市武道館弓道場', '2026-11-15'),
    ('第2回高校生講習会審査会(各地)', '各地弓道場', '2026-12-05'),
    ('第2回高校生講習会審査会(各地)', '各地弓道場', '2026-12-06'),
    ('第9回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2026-12-13'),
    ('第10回地方審査会(岡崎市)', '岡崎市中央総合公園弓道場', '2027-01-10'),
    ('第11回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2027-02-14'),
    ('第12回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2027-03-07'),
    ('第3回高校生講習会審査会(各地)', '各地弓道場', '2027-03-13'),
    ('第3回高校生講習会審査会(各地)', '各地弓道場', '2027-03-14')
) AS v (name, location, start_at);

INSERT INTO rank_changes VALUES
    ('add', 'shodan', '府連学生審査 無指定～四段 （受付 1/15(金)締切）', '吹田市立武道館弓道場', '2027-02-14'),
    ('add', 'nidan', '府連学生審査 無指定～四段 （受付 1/15(金)締切）', '吹田市立武道館弓道場', '2027-02-14'),
    ('add', 'sandan', '府連学生審査 無指定～四段 （受付 1/15(金)締切）', '吹田市立武道館弓道場', '2027-02-14'),
    ('add', 'none', '第240回石川県弓道連盟定期審査 前日不都合な無指定・初段と弐段～四段 （主に金沢地区以北）', '石川県立武道館弓道場', '2026-04-19'),
    ('add', 'shodan', '第240回石川県弓道連盟定期審査 前日不都合な無指定・初段と弐段～四段 （主に金沢地区以北）', '石川県立武道館弓道場', '2026-04-19');

CREATE TEMP TABLE rank_targets ON COMMIT DROP AS
SELECT c.action, s.id AS shinsa_id, r.id AS rank_id,
       EXISTS (SELECT 1 FROM ranks_shinsas x WHERE x.shinsa_id = s.id AND x.rank_id = r.id) AS is_linked
FROM rank_changes c
JOIN shinsas s ON s.name = c.name AND s.location = c.location AND s.start_at = c.start_at
JOIN ranks r ON r.code = c.code;

DO $$
DECLARE
    target_count INT;
    to_delete INT;
    to_add INT;
    all_kyu INT;
    without_mushitei INT;
    affected INT;
BEGIN
    SELECT count(*),
           count(*) FILTER (WHERE action = 'delete' AND is_linked),
           count(*) FILTER (WHERE action = 'add' AND NOT is_linked)
    INTO target_count, to_delete, to_add
    FROM rank_targets;

    SELECT count(*) INTO all_kyu
    FROM ranks_shinsas x JOIN ranks r ON r.id = x.rank_id
    WHERE r.code = 'kyo';

    IF target_count <> 41 THEN
        RAISE EXCEPTION '取消：應定位到 41 個目標，實際 %', target_count;
    END IF;

    IF to_delete = 0 AND to_add = 0 AND all_kyu = 0 THEN
        RAISE NOTICE '已套用過，不做任何變更';
        RETURN;
    END IF;

    IF to_delete <> 36 OR to_add <> 5 OR all_kyu <> 36 THEN
        RAISE EXCEPTION '取消：應刪 36、補 5、全庫級關聯 36，實際 %、%、%', to_delete, to_add, all_kyu;
    END IF;

    SELECT count(*) INTO without_mushitei
    FROM rank_targets t
    WHERE t.action = 'delete' AND NOT EXISTS (
        SELECT 1 FROM ranks_shinsas x JOIN ranks r ON r.id = x.rank_id
        WHERE x.shinsa_id = t.shinsa_id AND r.code = 'none'
    );
    IF without_mushitei <> 0 THEN
        RAISE EXCEPTION '取消：有 % 筆審查只有級、沒有無指定', without_mushitei;
    END IF;

    DELETE FROM ranks_shinsas x USING rank_targets t
    WHERE t.action = 'delete' AND x.shinsa_id = t.shinsa_id AND x.rank_id = t.rank_id;
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 36 THEN
        RAISE EXCEPTION '取消：應刪除 36 列，實際 %', affected;
    END IF;

    INSERT INTO ranks_shinsas (shinsa_id, rank_id)
    SELECT shinsa_id, rank_id FROM rank_targets WHERE action = 'add';
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 5 THEN
        RAISE EXCEPTION '取消：應新增 5 列，實際 %', affected;
    END IF;

    RAISE NOTICE '完成：刪除 36 列、新增 5 列';
END $$;

COMMIT;

-- 還原時手動執行以下 SQL（去掉每行開頭的「-- 」）。數量不符時同樣整批取消
-- ROLLBACK:
-- BEGIN;
-- LOCK TABLE ranks_shinsas IN SHARE ROW EXCLUSIVE MODE;
-- CREATE TEMP TABLE rank_restore (action TEXT, code TEXT, name TEXT, location TEXT, start_at TIMESTAMP) ON COMMIT DROP;
-- INSERT INTO rank_restore
-- SELECT 'add', 'kyo', v.name, v.location, v.start_at::timestamp
-- FROM (VALUES
--     ('第1回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2025-04-13'),
--     ('第2回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-05-18'),
--     ('第3回地方審査会(豊川市)', '豊川市武道館弓道場', '2025-06-15'),
--     ('第4回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-07-20'),
--     ('第1回高校生講習会審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-08-06'),
--     ('第1回高校生講習会審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-08-07'),
--     ('第5回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2025-08-10'),
--     ('第6回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-09-14'),
--     ('第7回地方審査会(岡崎市)', '岡崎中央総合公園弓道場', '2025-10-12'),
--     ('第8回地方審査会(豊川市)', '豊川市武道館弓道場', '2025-11-09'),
--     ('第2回高校生講習会審査会(各地)', '各地弓道場', '2025-12-06'),
--     ('第2回高校生講習会審査会(各地)', '各地弓道場', '2025-12-07'),
--     ('第9回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2025-12-14'),
--     ('第10回地方審査会(岡崎市)', '岡崎中央総合公園弓道場', '2026-01-11'),
--     ('第11回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2026-02-15'),
--     ('第12回地方審査会(名古屋市)', '日本ガイシスポーツプラザ弓道場', '2026-03-08'),
--     ('第3回高校生講習会審査会(各地)', '各地弓道場', '2026-03-14'),
--     ('第3回高校生講習会審査会(各地)', '各地弓道場', '2026-03-15'),
--     ('第1回地方審査会(津島市)', '津島市錬成館弓道場', '2026-04-12'),
--     ('第2回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2026-05-17'),
--     ('第3回地方審査会(豊川市)', '豊川市武道館弓道場', '2026-06-14'),
--     ('第4回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-07-19'),
--     ('第1回高校生講習会審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-08-05'),
--     ('第1回高校生講習会審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-08-06'),
--     ('第5回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-08-09'),
--     ('第6回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-09-13'),
--     ('第7回地方審査会(蒲郡市)', '蒲郡市民体育センター弓道場', '2026-10-11'),
--     ('第8回地方審査会(豊川市)', '豊川市武道館弓道場', '2026-11-15'),
--     ('第2回高校生講習会審査会(各地)', '各地弓道場', '2026-12-05'),
--     ('第2回高校生講習会審査会(各地)', '各地弓道場', '2026-12-06'),
--     ('第9回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2026-12-13'),
--     ('第10回地方審査会(岡崎市)', '岡崎市中央総合公園弓道場', '2027-01-10'),
--     ('第11回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2027-02-14'),
--     ('第12回地方審査会(名古屋市)', 'NGKスポーツプラザ弓道場', '2027-03-07'),
--     ('第3回高校生講習会審査会(各地)', '各地弓道場', '2027-03-13'),
--     ('第3回高校生講習会審査会(各地)', '各地弓道場', '2027-03-14')
-- ) AS v (name, location, start_at);
-- INSERT INTO rank_restore VALUES
--     ('delete', 'shodan', '府連学生審査 無指定～四段 （受付 1/15(金)締切）', '吹田市立武道館弓道場', '2027-02-14'),
--     ('delete', 'nidan', '府連学生審査 無指定～四段 （受付 1/15(金)締切）', '吹田市立武道館弓道場', '2027-02-14'),
--     ('delete', 'sandan', '府連学生審査 無指定～四段 （受付 1/15(金)締切）', '吹田市立武道館弓道場', '2027-02-14'),
--     ('delete', 'none', '第240回石川県弓道連盟定期審査 前日不都合な無指定・初段と弐段～四段 （主に金沢地区以北）', '石川県立武道館弓道場', '2026-04-19'),
--     ('delete', 'shodan', '第240回石川県弓道連盟定期審査 前日不都合な無指定・初段と弐段～四段 （主に金沢地区以北）', '石川県立武道館弓道場', '2026-04-19');
-- DO $$
-- DECLARE
--     affected INT;
-- BEGIN
--     DELETE FROM ranks_shinsas x USING rank_restore c, shinsas s, ranks r
--     WHERE c.action = 'delete' AND s.name = c.name AND s.location = c.location AND s.start_at = c.start_at
--       AND r.code = c.code AND x.shinsa_id = s.id AND x.rank_id = r.id;
--     GET DIAGNOSTICS affected = ROW_COUNT;
--     IF affected <> 5 THEN RAISE EXCEPTION '取消還原：應刪除 5 列，實際 %', affected; END IF;
--     INSERT INTO ranks_shinsas (shinsa_id, rank_id)
--     SELECT s.id, r.id FROM rank_restore c
--     JOIN shinsas s ON s.name = c.name AND s.location = c.location AND s.start_at = c.start_at
--     JOIN ranks r ON r.code = c.code
--     WHERE c.action = 'add';
--     GET DIAGNOSTICS affected = ROW_COUNT;
--     IF affected <> 36 THEN RAISE EXCEPTION '取消還原：應新增 36 列，實際 %', affected; END IF;
-- END $$;
-- COMMIT;
