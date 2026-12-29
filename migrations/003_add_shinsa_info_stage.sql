-- 記錄每筆審查的資訊階段
--   0 = outline：只有大表或細項
--   1 = youkou_published：要項已發布
-- 只升不降：loader 與 pipelines 更新時取舊值與新值中較大的，簡略資料不會把階段降回去。
-- 現有資料全部為 0。
-- 必須先執行本檔，再執行新版 loader、爬蟲或網站。可重複執行。

BEGIN;

ALTER TABLE shinsas
    ADD COLUMN IF NOT EXISTS info_stage INTEGER NOT NULL DEFAULT 0;

-- loader 的中轉表是常駐資料表，已存在時不會被 CREATE TABLE IF NOT EXISTS 更新。
-- 空白代表 CSV 沒有提供，由 loader 當成 0
ALTER TABLE IF EXISTS staging_shinsas
    ADD COLUMN IF NOT EXISTS info_stage INTEGER;

COMMIT;

-- 還原時手動執行以下 SQL（會刪除已儲存的資訊階段）。必須先換回舊版程式
-- ROLLBACK:
-- BEGIN;
-- ALTER TABLE IF EXISTS staging_shinsas DROP COLUMN IF EXISTS info_stage;
-- ALTER TABLE shinsas DROP COLUMN IF EXISTS info_stage;
-- COMMIT;
