import csv
import os
import psycopg2

from loguru import logger
from pathlib import Path
from dotenv import load_dotenv
from configs import config_helper
from shared.constants import DISABLED_RANK_CODES

# 環境變數載入防禦
ENV_PATH = Path(__file__).resolve().parent / "env" / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Clean CSV 的必要欄位；網址欄位為後來新增，舊 CSV 可以沒有
REQUIRED_COLUMNS = [
    "name", "type", "location", "start_at", "candidate_type",
    "delivery_method_type", "note", "federation_name", "ranks",
    "file_name", "url_hash"
]
OPTIONAL_COLUMNS = ["source_url", "source_page_url", "info_stage"]

def load_all_clean_data():
    """
    Loader 階段：
    自動掃描 Staging 產出的所有 CSV 檔案，
    透過 PostgreSQL 連線與集合操作將審查資料安全載入資料庫。
    """
    logger.info("Initiating global clean data loading pipeline")

    try:
        config = config_helper.load_config()
    except Exception as e:
        logger.exception("Loader initialization failed: Configuration block load error")
        return

    global_settings = config.get("global", {})
    input_dir = Path(global_settings.get("output_folder", ""))
    logger.debug(f"Scanning target clean dataset directory: '{input_dir}'")
    
    if not input_dir.exists():
        logger.error(f"Directory error: Target output folder '{input_dir}' does not exist")
        raise FileNotFoundError(f"Clean CSV directory missing: {input_dir}")

    # 取得「所有縣市、所有年份」的 CSV (*_shinsas.csv)
    # 依檔名（年份開頭）排序，讓較新年份的檔案固定後載入並覆蓋舊資料
    clean_csv_files = sorted(input_dir.glob("*_shinsas.csv"))

    if not clean_csv_files:
        logger.error(f"Data missing: No matching *_shinsas.csv files found in '{input_dir}'")
        raise FileNotFoundError(f"No target Clean CSV files found in directory: {input_dir}")

    logger.info(f"Scan completed | Found {len(clean_csv_files)} clean CSV files to load | Target host: {os.getenv('DB_HOST')}")

    try:
        logger.debug("Establishing connection to PostgreSQL database")
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST"),
            database=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            port=os.getenv("DB_PORT")
        )
            
        conn.autocommit = False
        logger.debug("Database connection established and autocommit disabled")

    except Exception as e:
        logger.exception(f"Database connection failed: Unable to connect to host '{os.getenv('DB_HOST')}' or database '{os.getenv('DB_NAME')}'")
        raise e

    try:
        with conn.cursor() as cur:
            total_loaded_files = 0

            # 建立中轉表
            cur.execute(r"""
                CREATE UNLOGGED TABLE IF NOT EXISTS staging_shinsas (
                    name VARCHAR(255),
                    type INT,
                    location VARCHAR(255),
                    start_at TIMESTAMP,
                    candidate_type INT,
                    delivery_method_type INT,
                    note TEXT,
                    federation_name VARCHAR(100),
                    ranks TEXT,
                    file_name TEXT,
                    url_hash TEXT,
                    source_url TEXT,
                    source_page_url TEXT,
                    info_stage INT
                );
            """)

            # 開啟糢糊比對
            cur.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

            for csv_path in clean_csv_files:
                filename = csv_path.name
                logger.info(f"Initiating bulk COPY stage for staging dataset: '{filename}'")

                # 建立中轉表
                cur.execute("TRUNCATE TABLE staging_shinsas;")

                # 依 CSV 標題決定讀取欄位，沒有網址欄位的舊 CSV 仍可載入，網址留空
                with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
                    csv_columns = next(csv.reader(f), [])
                missing_columns = [col for col in REQUIRED_COLUMNS if col not in csv_columns]
                unknown_columns = [col for col in csv_columns if col not in REQUIRED_COLUMNS + OPTIONAL_COLUMNS]
                if missing_columns or unknown_columns:
                    raise ValueError(f"Unexpected columns in '{filename}' | Missing: {missing_columns} | Unknown: {unknown_columns}")

                logger.debug(f"Streaming data packet via STDIN into staging table for: '{filename}'")
                with open(csv_path, 'r', encoding='utf-8') as f:
                    copy_sql = f"""
                        COPY staging_shinsas({", ".join(csv_columns)})
                        FROM STDIN WITH (FORMAT csv, HEADER true, NULL '');
                    """
                    cur.copy_expert(copy_sql, f)

                # 準備與加工暫存數據
                prepare_data_sql = r"""
                    -- A. 建立結構完全扁平的暫時加工表
                    CREATE TEMP TABLE IF NOT EXISTS temp_shinsa_prepared (
                        name VARCHAR(255),
                        type INT,
                        location VARCHAR(255),
                        start_at TIMESTAMP,
                        candidate_type INT,
                        delivery_method_type INT,
                        note TEXT,
                        federation_id UUID,
                        kyudojo_id UUID,
                        ranks TEXT,
                        source_url TEXT,
                        source_page_url TEXT,
                        info_stage INT
                    ) ON COMMIT DROP;

                    -- 所有檔案共用同一個 transaction，載入每個檔案前先清空前一個檔案的資料
                    TRUNCATE TABLE temp_shinsa_prepared;

                    -- B. 將 CSV 原始資料與連盟 ID 塞進暫存表
                    INSERT INTO temp_shinsa_prepared (
                        name, type, location, delivery_method_type, start_at, note,
                        federation_id, ranks, source_url, source_page_url, info_stage
                    )
                    -- 內容相同但來源不同的審查合併成一筆，整組網址取自同一列，優先選資訊階段較高的，再選有 PDF 直連的
                    SELECT DISTINCT ON (
                        s.name, s.type, s.location, s.delivery_method_type, s.start_at, s.note,
                        f.id, s.ranks
                    )
                        s.name, s.type, s.location, s.delivery_method_type, s.start_at, s.note,
                        f.id, s.ranks, s.source_url, s.source_page_url, COALESCE(s.info_stage, 0)
                    FROM staging_shinsas s
                    LEFT JOIN federations f ON f.name = s.federation_name
                    ORDER BY
                        s.name, s.type, s.location, s.delivery_method_type, s.start_at, s.note,
                        f.id, s.ranks,
                        COALESCE(s.info_stage, 0) DESC,
                        (s.source_url IS NULL), (s.source_page_url IS NULL), s.source_url, s.source_page_url;

                    -- C. 執行模糊比對更新 kyudojo_id
                    UPDATE temp_shinsa_prepared t
                    SET kyudojo_id = (
                        SELECT k.id 
                        FROM kyudojos k
                        JOIN federations f ON k.prefecture_code = f.prefecture_code
                        WHERE f.id = t.federation_id
                          AND similarity(k.name, t.location) >= 0.6
                        ORDER BY similarity(k.name, t.location) DESC 
                        LIMIT 1
                    );
                """
                cur.execute(prepare_data_sql)

                # 依據 COUNT() FILTER 統計並回報 kyudojo_id 模糊比對失敗的資料品質警告
                quality_check_sql = r"""
                    SELECT
                        COUNT(*) AS total_rows,
                        COUNT(*) FILTER (WHERE kyudojo_id IS NULL) AS match_failed_rows,
                        (SELECT COUNT(*) FROM staging_shinsas) AS staged_rows
                    FROM temp_shinsa_prepared;
                """
                cur.execute(quality_check_sql)
                total_rows, match_failed_rows, staged_rows = cur.fetchone()

                if staged_rows > total_rows:
                    logger.info(f"Collapsed {staged_rows - total_rows} identical duplicate rows within file: '{filename}'")
                    cur.execute(r"""
                        SELECT name, location, start_at,
                            STRING_AGG(DISTINCT CONCAT('[PDF: ', COALESCE(source_url, '-'), ' | Page: ', COALESCE(source_page_url, '-'), ']'), ' ')
                        FROM staging_shinsas
                        GROUP BY name, type, location, delivery_method_type, start_at, note, federation_name, ranks
                        HAVING COUNT(*) > 1;
                    """)
                    for name, location, start_at, sources in cur.fetchall():
                        logger.info(f"Merged sources for '{name} | {location} | {start_at}': {sources}")

                # 同一檔案內同一筆審查的內容不一致時，無法判斷哪一列較新，停止並列出
                cur.execute(r"""
                    SELECT name, location, start_at
                    FROM temp_shinsa_prepared
                    WHERE start_at IS NOT NULL
                    GROUP BY name, location, start_at
                    HAVING COUNT(*) > 1
                    ORDER BY start_at, name, location;
                """)
                conflicts = cur.fetchall()
                if conflicts:
                    conflict_list = "; ".join(f"{name} | {location} | {start_at}" for name, location, start_at in conflicts)
                    raise ValueError(f"Conflicting rows for the same shinsa within file '{filename}': {conflict_list}")

                if match_failed_rows > 0:
                    logger.warning(
                        f"Data quality alert | File: '{filename}' | "
                        f"Fuzzy matching failure rate: {match_failed_rows}/{total_rows} "
                        f"records failed to map a valid 'kyudojo_id' (similarity < 0.6)"
                    )
                else:
                    logger.debug(f"Data quality check passed | File: '{filename}' | All {total_rows} records mapped successfully")

                logger.debug(f"[{filename}] Initiating multi-step relational data persistence")

                # 建立用於接收主表 UPSERT 結果的實體 ID 暫存表
                cur.execute(r"""
                    CREATE TEMP TABLE IF NOT EXISTS temp_upserted_results (
                        id UUID, name VARCHAR(255), location VARCHAR(255), start_at TIMESTAMP
                    ) ON COMMIT DROP;

                    TRUNCATE TABLE temp_upserted_results;
                """)

                # 執行主表 shinsas 的 UPSERT 寫入
                shinsa_upsert_sql = r"""
                    WITH upsert_action AS (
                        INSERT INTO shinsas (
                            name, type, location, delivery_method_type, start_at, note, federation_id, kyudojo_id,
                            source_url, source_page_url, info_stage
                        )
                        SELECT name, type, location, delivery_method_type, start_at, note, federation_id, kyudojo_id,
                            source_url, source_page_url, info_stage
                        FROM temp_shinsa_prepared
                        ON CONFLICT (name, location, start_at)
                        DO UPDATE SET
                            -- 新值空白代表未知，不是刪除，因此保留舊值
                            note = COALESCE(EXCLUDED.note, shinsas.note),
                            federation_id = COALESCE(EXCLUDED.federation_id, shinsas.federation_id),
                            kyudojo_id = COALESCE(EXCLUDED.kyudojo_id, shinsas.kyudojo_id),
                            -- 兩個網址來自同一份來源，成對更新；新值兩者皆空才保留舊的整組
                            source_url = CASE
                                WHEN EXCLUDED.source_url IS NULL AND EXCLUDED.source_page_url IS NULL
                                THEN shinsas.source_url ELSE EXCLUDED.source_url END,
                            source_page_url = CASE
                                WHEN EXCLUDED.source_url IS NULL AND EXCLUDED.source_page_url IS NULL
                                THEN shinsas.source_page_url ELSE EXCLUDED.source_page_url END,
                            -- 只升不降，簡略資料不會把階段降回去
                            info_stage = GREATEST(shinsas.info_stage, EXCLUDED.info_stage),
                            updated_at = CURRENT_TIMESTAMP
                        -- 現有資料的資訊階段較高時整筆不更新；沒有回傳 id，後面的段位步驟也不會動到
                        WHERE EXCLUDED.info_stage >= shinsas.info_stage
                        RETURNING id, name, location, start_at
                    )
                    INSERT INTO temp_upserted_results SELECT id, name, location, start_at FROM upsert_action;
                """
                cur.execute(shinsa_upsert_sql)

                # 取得本次處理的總筆數統計
                cur.execute("SELECT COUNT(*) FROM temp_upserted_results;")
                upserted_count = cur.fetchone()[0]

                # 列出因現有資料階段較高而跳過的審查
                cur.execute(r"""
                    SELECT s.name, s.location, s.start_at, t.info_stage, s.info_stage
                    FROM temp_shinsa_prepared t
                    JOIN shinsas s
                      ON s.name = t.name AND s.location = t.location AND s.start_at = t.start_at
                    WHERE t.info_stage < s.info_stage
                    ORDER BY s.start_at, s.name;
                """)
                skipped_rows = cur.fetchall()
                for name, location, start_at, new_stage, current_stage in skipped_rows:
                    logger.info(f"Lower info stage skipped | File: '{filename}' | {name} | {location} | {start_at} | Stage: {new_stage} < {current_stage}")
                if skipped_rows:
                    logger.info(f"Skipped {len(skipped_rows)} records with a lower info stage in file: '{filename}'")

                # 建立用於清洗 shinsas, ranks 多對多關係的外鍵安全對齊暫存表
                cur.execute(r"""
                    CREATE TEMP TABLE IF NOT EXISTS temp_ranks_to_insert (
                        shinsa_id UUID, rank_id UUID
                    ) ON COMMIT DROP;

                    TRUNCATE TABLE temp_ranks_to_insert;
                """)

                # 橫向正則拆分字串並與正式段位表進行 JOIN 關聯
                rank_split_sql = r"""
                    INSERT INTO temp_ranks_to_insert (shinsa_id, rank_id)
                    SELECT
                        u.id AS shinsa_id,
                        r.id AS rank_id
                    FROM temp_upserted_results u
                    JOIN temp_shinsa_prepared t
                      ON u.name = t.name AND u.location = t.location AND u.start_at = t.start_at

                    -- A. 先在最外層用 LATERAL 把字串炸開成多行
                    CROSS JOIN LATERAL regexp_split_to_table(t.ranks, '\s*[|]+\s*') AS split_rank_raw

                    -- B. 透過 JOIN 正式段位表（ranks）完成對齊防禦，停用的段位不建立關聯
                    JOIN ranks r ON r.name = split_rank_raw AND r.code != ALL(%s)

                    -- C. 透過 WHERE 條件過濾掉任何空字串或純空格引起的噪聲
                    WHERE split_rank_raw IS NOT NULL
                      AND TRIM(split_rank_raw) != '';
                """
                cur.execute(rank_split_sql, (DISABLED_RANK_CODES,))

                # 列出段位空白或對不到主檔的審查；兩者都加入保護名單，只補上對得到的段位，不清除舊段位
                cur.execute(r"""
                    SELECT u.id::text, u.name, u.start_at, t.ranks, (
                        SELECT STRING_AGG(label, ', ')
                        FROM regexp_split_to_table(t.ranks, '\s*[|]+\s*') AS label
                        WHERE TRIM(label) != ''
                          AND NOT EXISTS (SELECT 1 FROM ranks r WHERE r.name = label AND r.code != ALL(%s))
                    ) AS unmatched
                    FROM temp_upserted_results u
                    JOIN temp_shinsa_prepared t
                      ON u.name = t.name AND u.location = t.location AND u.start_at = t.start_at
                    ORDER BY u.start_at, u.name;
                """, (DISABLED_RANK_CODES,))
                protected_ids = []
                for shinsa_id, name, start_at, ranks_text, unmatched in cur.fetchall():
                    is_blank = not (ranks_text or "").strip(" |")
                    if not is_blank and not unmatched:
                        continue

                    protected_ids.append(shinsa_id)
                    reason = "No entry rank" if is_blank else f"Unmatched ranks: {unmatched}"
                    logger.warning(f"{reason} | Existing ranks kept | File: '{filename}' | {name} | {start_at} | Ranks text: '{ranks_text or ''}'")

                # 清除這批審查歷史上綁定的舊段位關係
                cur.execute(r"""
                    DELETE FROM ranks_shinsas
                    WHERE shinsa_id IN (SELECT shinsa_id FROM temp_ranks_to_insert)
                      AND shinsa_id != ALL(%s::uuid[]);
                """, (protected_ids,))

                # 將全新的多對多關係實體寫入
                cur.execute(r"""
                    INSERT INTO ranks_shinsas (shinsa_id, rank_id)
                    SELECT shinsa_id, rank_id
                    FROM temp_ranks_to_insert
                    ON CONFLICT DO NOTHING;
                """)

                # CSV 處理完畢，發出結構化資訊回報
                inserted_relations_count = cur.rowcount
                logger.info(
                    f"Database batch synchronization completed for: '{filename}' | "
                    f"Synced {upserted_count} shinsas records | "
                    f"Linked {inserted_relations_count} rank relations to ranks_shinsas"
                )
                total_loaded_files += 1

        logger.debug("Committing database core transaction packet")
        conn.commit()

        logger.info(f"Global load transaction committed successfully | Processed files: {total_loaded_files}/{len(clean_csv_files)}")

    except Exception as e:
        logger.exception("Database pipeline transactional failure detected | Triggering database rollback")
        conn.rollback()
        raise e

    finally:
        try:
            with conn.cursor() as cur:
                cur.execute("TRUNCATE TABLE staging_shinsas;")
            conn.commit()
            logger.debug("Staging transaction cleaner executed: Mid-table truncated")
        except Exception:
            pass
        conn.close()
        logger.debug("Database pipe stream safely closed")

if __name__ == "__main__":
    load_all_clean_data()
