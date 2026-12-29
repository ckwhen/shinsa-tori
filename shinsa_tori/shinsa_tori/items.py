import scrapy

class DocumentItem(scrapy.Item):
    file_urls = scrapy.Field()
    files = scrapy.Field()

    title = scrapy.Field()
    year = scrapy.Field()
    source_page_url = scrapy.Field()

class ShinsaItem(scrapy.Item):
    id = scrapy.Field()
    name = scrapy.Field()
    type = scrapy.Field()
    location = scrapy.Field()
    start_at = scrapy.Field()
    candidate_type = scrapy.Field()
    delivery_method_type = scrapy.Field()
    note = scrapy.Field()
    federation_name = scrapy.Field()
    source_url = scrapy.Field()
    source_page_url = scrapy.Field()
    # 資訊階段：0 = 大表／細項，1 = 要項已發布；沒給值時寫入 0
    info_stage = scrapy.Field()

    ranks = scrapy.Field()
    # 原始段位文字，只供警告使用，不寫入資料庫
    ranks_text = scrapy.Field()

class KyudojoItem(scrapy.Item):
    name = scrapy.Field()
    address = scrapy.Field()
    phone = scrapy.Field()
    prefecture_code = scrapy.Field()
    latitude = scrapy.Field()
    longitude = scrapy.Field()

class FederationItem(scrapy.Item):
    name = scrapy.Field()
    code = scrapy.Field()
    prefecture_code = scrapy.Field()
    region_name = scrapy.Field()