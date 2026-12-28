-- 保留每筆審查的官方來源網址
--   source_url：PDF 直連網址
--   source_page_url：公告頁網址
-- 兩者皆為 NULL 代表沒有官方網址（例如手動整理的檔案，或新增欄位前的舊資料）。
-- 必須先執行本檔，再執行新版 loader 或爬蟲。可重複執行。

BEGIN;

ALTER TABLE shinsas
    ADD COLUMN IF NOT EXISTS source_url TEXT,
    ADD COLUMN IF NOT EXISTS source_page_url TEXT;

-- loader 的中轉表是常駐資料表，已存在時不會被 CREATE TABLE IF NOT EXISTS 更新
ALTER TABLE IF EXISTS staging_shinsas
    ADD COLUMN IF NOT EXISTS source_url TEXT,
    ADD COLUMN IF NOT EXISTS source_page_url TEXT;

COMMIT;

-- 還原時手動執行以下 SQL（會刪除已儲存的網址）
-- ROLLBACK:
-- BEGIN;
-- ALTER TABLE IF EXISTS staging_shinsas DROP COLUMN IF EXISTS source_url, DROP COLUMN IF EXISTS source_page_url;
-- ALTER TABLE shinsas DROP COLUMN IF EXISTS source_url, DROP COLUMN IF EXISTS source_page_url;
-- COMMIT;
