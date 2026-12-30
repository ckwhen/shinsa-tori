import hashlib
import json

from loguru import logger
from pathlib import Path
from scrapy.pipelines.files import FilesPipeline
from scrapy.exceptions import DropItem
from scrapy.http import Request
from shared.constants import DISABLED_RANK_CODES
from shinsa_tori.database.connect import get_db_pool
from shinsa_tori.items import (
    ShinsaItem,
    FederationItem,
    KyudojoItem,
    DocumentItem
)
from w3lib.url import safe_url_string

class ShinsaToriFilesPipeline(FilesPipeline):
    def get_media_requests(self, item, info):
        if not isinstance(item, DocumentItem):
            return

        for file_url in item.get('file_urls', []):
            yield Request(
                file_url, 
                meta={
                    'title': item.get('title'),
                    'year': item.get('year')
                }
            )

    def file_path(self, request, response=None, info=None, *, item=None):
        url_hash = hashlib.shake_256(request.url.encode()).hexdigest(5)

        year = request.meta.get('year')
        title = request.meta.get('title')

        custom_filename = f"{year}_{title}_{url_hash}.pdf"
        
        return f"full/{custom_filename}"

    def item_completed(self, results, item, info):
        # 在 PDF 旁寫入同名 .json 保留官方網址；檔名只有 url_hash，無法反推原網址
        for ok, file_info in results:
            if not ok:
                continue

            pdf_path = Path(self.store.basedir) / file_info['path']
            source_info = {
                'source_url': file_info['url'],
                'source_page_url': item.get('source_page_url') or '',
            }
            pdf_path.with_suffix('.json').write_text(
                json.dumps(source_info, ensure_ascii=False, indent=2),
                encoding='utf-8'
            )

        return super().item_completed(results, item, info)

class ShinsaToriPipeline:
    def __init__(self, crawler=None):
        self.db_pool = None
        self.crawler = crawler
    
    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler=crawler)

    def open_spider(self):
        if self.db_pool is None:
            try:
                self.db_pool = get_db_pool()
                if self.crawler and self.crawler.spider:
                    self.crawler.spider.logger.info("--- ShinsaToriPipeline 資料庫連線池初始化成功 ---")
            except Exception as e:
                if self.crawler and self.crawler.spider:
                    self.crawler.spider.logger.error(f"❌ ShinsaToriPipeline 連線池建立失敗: {e}")

    def process_item(self, item, spider):
        if not isinstance(item, ShinsaItem):
            return item

        if not self.db_pool:
            return item

        conn = self.db_pool.getconn()

        try:
            with conn.cursor() as cur:
                upsert_shinsa_sql = """
                    INSERT INTO shinsas (
                        name,
                        type,
                        location,
                        delivery_method_type,
                        start_at,
                        note,
                        federation_id,
                        kyudojo_id,
                        source_url,
                        source_page_url,
                        info_stage
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s,
                        (SELECT id FROM federations WHERE name = %s LIMIT 1),
                        (
                            SELECT k.id
                            FROM kyudojos k
                            JOIN federations f ON k.prefecture_code = f.prefecture_code
                            CROSS JOIN (SELECT %s AS loc, %s AS fed_name) tmp
                            WHERE f.name = tmp.fed_name
                              AND similarity(k.name, tmp.loc) >= 0.6
                            ORDER BY similarity(k.name, tmp.loc) DESC
                            LIMIT 1
                        ),
                        %s, %s, %s
                    )
                    ON CONFLICT (name, location, start_at)
                    DO UPDATE SET
                        note = EXCLUDED.note,
                        federation_id = EXCLUDED.federation_id,
                        kyudojo_id = EXCLUDED.kyudojo_id,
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
                    -- 現有資料的資訊階段較高時整筆不更新，也不會回傳 id
                    WHERE EXCLUDED.info_stage >= shinsas.info_stage
                    RETURNING id;
                """
                cur.execute(upsert_shinsa_sql, (
                    item['name'],
                    item['type'],
                    item.get('location'),
                    item['delivery_method_type'],
                    item['start_at'],
                    item.get('note'),
                    item['federation_name'],
                    item.get('location'),
                    item['federation_name'],
                    # 統一成編碼後的網址，與 PDF 下載流程的格式一致；已編碼的不會重複編碼
                    safe_url_string(item.get('source_url') or '') or None,
                    safe_url_string(item.get('source_page_url') or '') or None,
                    item.get('info_stage') or 0
                ))

                upserted_row = cur.fetchone()
                if upserted_row is None:
                    # 沒有寫入任何資料，段位也不動
                    conn.commit()
                    logger.info(
                        f"Lower info stage skipped | {item['name']} | {item.get('location')} | {item['start_at']} | "
                        f"Stage: {item.get('info_stage') or 0}"
                    )
                    return item

                self._sync_ranks(cur, upserted_row[0], item)

            conn.commit()
            spider.logger.info(f"✨ [純 SQL 同步成功] {item['name']} ({item['start_at']})")

        except Exception as e:
            conn.rollback()
            spider.logger.error(f"❌ [純 SQL 寫入失敗] 事務已回滾。原因: {e}")
            raise DropItem(f"無法寫入資料庫: {item['name']}")

        finally:
            self.db_pool.putconn(conn)

        return item

    def _sync_ranks(self, cur, shinsa_id, item):
        """段位空白或對不到主檔時警告，只補上對得到的段位，不清除舊段位；全部對得到才整組替換"""
        ranks = item.get('ranks') or []
        cur.execute(
            "SELECT name, id FROM ranks WHERE name = ANY(%s) AND code != ALL(%s);",
            (ranks, DISABLED_RANK_CODES)
        )
        rank_ids = dict(cur.fetchall())
        unmatched = [rank for rank in ranks if rank not in rank_ids]

        if not ranks or unmatched:
            reason = f"Unmatched ranks: {unmatched}" if unmatched else "No entry rank"
            logger.warning(
                f"{reason} | Existing ranks kept | {item['name']} | {item['start_at']} | "
                f"Source text: '{item.get('ranks_text') or ''}'"
            )
        else:
            cur.execute("DELETE FROM ranks_shinsas WHERE shinsa_id = %s;", (shinsa_id,))

        cur.executemany(
            "INSERT INTO ranks_shinsas (shinsa_id, rank_id) VALUES (%s, %s) ON CONFLICT DO NOTHING;",
            [(shinsa_id, rank_id) for rank_id in rank_ids.values()]
        )

    def close_spider(self):
        pass

class FederationPipeline:
    def __init__(self, crawler=None):
        self.db_pool = None
        self.crawler = crawler

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler=crawler)

    def open_spider(self):
        if self.db_pool is None:
            try:
                self.db_pool = get_db_pool()
                if self.crawler and self.crawler.spider:
                    self.crawler.spider.logger.info("--- FederationPipeline 資料庫連線池初始化成功 ---")
            except Exception as e:
                if self.crawler and self.crawler.spider:
                    self.crawler.spider.logger.error(f"❌ FederationPipeline 連線池建立失敗: {e}")

    def process_item(self, item, spider):
        if not isinstance(item, FederationItem):
            return item

        if not self.db_pool:
            return item

        conn = self.db_pool.getconn()

        try:
            with conn.cursor() as cur:
                insert_federation_sql = """
                    INSERT INTO federations (
                        name,
                        code,
                        prefecture_code,
                        region_id
                    )
                    SELECT 
                        %s,
                        %s,
                        %s,
                        (SELECT id FROM regions WHERE name_ja LIKE %s || '%%')
                    ON CONFLICT (code)
                    DO NOTHING;
                """

                cur.execute(insert_federation_sql, (
                    item['name'],
                    item['code'],
                    item['prefecture_code'],
                    item['region_name']
                ))

            conn.commit()
            spider.logger.info(f"✨ [純 SQL 同步成功] 地方連盟: {item['name']} ({item['region_name']})")

        except Exception as e:
            conn.rollback()
            spider.logger.error(f"❌ [純 SQL 寫入失敗] 事務已回滾。連盟: {item['name']}，原因: {e}")
            raise DropItem(f"無法寫入資料庫: {item['name']}")

        finally:
            # 100% 延用您的釋放連線回池風格
            self.db_pool.putconn(conn)

        return item

    def close_spider(self):
        pass

class KyudojoPipeline:
    def __init__(self, crawler=None):
        self.db_pool = None
        self.crawler = crawler

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler=crawler)

    def open_spider(self):
        if self.db_pool is None:
            try:
                self.db_pool = get_db_pool()
                if self.crawler and self.crawler.spider:
                    self.crawler.spider.logger.info("--- KyudojoPipeline 資料庫連線池初始化成功 ---")
            except Exception as e:
                if self.crawler and self.crawler.spider:
                    self.crawler.spider.logger.error(f"❌ KyudojoPipeline 連線池建立失敗: {e}")

    def process_item(self, item, spider):
        if not isinstance(item, KyudojoItem):
            return item

        if not self.db_pool:
            return item

        conn = self.db_pool.getconn()

        try:
            with conn.cursor() as cur:
                insert_kyudojo_sql = """
                    INSERT INTO kyudojos (
                        name,
                        address,
                        phone,
                        latitude,
                        longitude,
                        prefecture_code
                    )
                    SELECT %s, %s, %s, %s, %s, p.code
                    FROM prefectures p
                    WHERE p.code = %s
                    ON CONFLICT (id)
                    DO NOTHING;
                """

                lat_val = float(item['latitude']) if item['latitude'] else None
                lng_val = float(item['longitude']) if item['longitude'] else None

                cur.execute(insert_kyudojo_sql, (
                    item['name'],
                    item['address'],
                    item['phone'],
                    lat_val,
                    lng_val,
                    item['prefecture_code']
                ))

            conn.commit()
            spider.logger.info(f"✨ [純 SQL 同步成功] 弓道場: {item['name']} ({item['prefecture_code']})")

        except Exception as e:
            conn.rollback()
            spider.logger.error(f"❌ [純 SQL 寫入失敗] 事務已回滾。道場: {item['name']}，原因: {e}")
            raise DropItem(f"無法寫入資料庫: {item['name']}")

        finally:
            self.db_pool.putconn(conn)

        return item

    def close_spider(self):
        if self.db_pool:
            self.db_pool.closeall()
            if self.crawler and self.crawler.spider:
                self.crawler.spider.logger.info("PostgreSQL 連線池已安全關閉。")