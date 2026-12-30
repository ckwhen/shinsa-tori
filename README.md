# shinsa-tori

擷取日本各地弓道連盟的審查公告，整理成一致的格式並存入 PostgreSQL，供查詢網站 [Kyudo Tori](https://kyudo-tori.vercel.app) 使用。

> 本專案是個人專案，與各弓道連盟無關。審查資訊請以各連盟的官方公告為準。

## 功能

- 下載並解析連盟公開的網頁與 PDF
- 把日期、地點、段位整理成一致的格式，並比對對應的弓道場
- 保留每筆資料的官方公告頁與 PDF 網址（來源有提供時）
- 記錄資訊階段：僅有概要，或要項已發布；較簡略的資料不會覆蓋較完整的資料
- 來源沒有寫的資訊留空，並在紀錄中列出無法判斷的項目，不自行推測

## 收錄地區

目前收錄 10 個都道府縣（2026 年 12 月）：

| 寫入方式 | 地區 |
|---|---|
| 完整流程 | 北海道（札幌）、千葉、福岡 |
| 爬蟲直接寫入資料庫 | 東京（第一、第二地區）、神奈川、石川、愛知、大阪、高知、鹿兒島 |

直接寫入是早期的做法，之後會逐步移到完整流程；新增的爬蟲一律使用完整流程。東京第三地區已有爬蟲，但尚未收錄資料。

## 資料流程

```text
爬蟲下載 PDF → pdf_extractor → raw_data_transformer → clean_data_loader → PostgreSQL
```

| 階段 | 程式 | 做什麼 | 產出 |
|---|---|---|---|
| 1. 下載 | `shinsa_tori/shinsa_tori/spiders/` | 從連盟官網下載 PDF | `shinsa_tori/downloads/full/*.pdf` |
| 2. 擷取 | `pdf_extractor.py` | 取出 PDF 裡的表格 | `shinsa_tori/downloads/raw/*.csv` |
| 3. 整理 | `raw_data_transformer.py` | 統一日期、地點與段位格式 | `shinsa_tori/outputs/*_shinsas.csv` |
| 4. 寫入 | `clean_data_loader.py` | 比對弓道場，新增或更新資料庫 | PostgreSQL |

每個階段的檔案都會保留，可以單獨檢查。各地區的欄位對應與段位規則寫在 [`configs/config.yaml`](./configs/config.yaml)，說明見 [`configs/README.md`](./configs/README.md)。

## Tech Stack

| 項目 | 使用技術 |
|---|---|
| 語言 | Python 3.13 |
| 爬蟲 | Scrapy |
| PDF 與資料處理 | pdfplumber、pandas |
| 資料庫 | PostgreSQL、psycopg2 |
| 套件管理 | Poetry |
| 本機資料庫 | Docker Compose |

## 本機開發

需要 Python 3.13、Poetry 2、Docker，以及 PostgreSQL 的開發工具（安裝 `psycopg2` 時需要 `pg_config`）。

1. 下載並安裝套件

   ```bash
   git clone https://github.com/ckwhen/shinsa-tori.git
   cd shinsa-tori
   poetry install
   ```

2. 建立 `env/.env`

   ```dotenv
   DB_HOST=localhost
   DB_PORT=5433
   DB_NAME=kyudo_tori
   DB_USER=postgres
   DB_PASSWORD=postgres
   ```

3. 啟動本機資料庫。如果已經照 kyudo-tori 的 README 建好資料庫，可以跳過這一步。

   ```bash
   docker compose --env-file env/.env up -d
   ```

4. 建立資料表。資料表結構由 [kyudo-tori](https://github.com/ckwhen/kyudo-tori) 管理，請在該專案的資料夾執行：

   ```bash
   DRIZZLE_DATABASE_URL=postgresql://postgres:postgres@localhost:5433/kyudo_tori pnpm drizzle-kit push
   ```

   這個指令會直接修改資料庫結構，請只對本機資料庫執行。

5. 下載 PDF，再執行後續階段（以千葉為例）

   ```bash
   cd shinsa_tori
   poetry run scrapy crawl chiba_spider
   cd ..
   poetry run python main.py chiba
   ```

> **目前的限制**：段位、地區與都道府縣的基礎資料還沒有放進這個專案。全新的資料庫可以跑完流程，但審查資料不會連到連盟與段位。

### 常用指令

| 指令 | 用途 | 執行位置 |
|---|---|---|
| `poetry run scrapy list` | 列出所有爬蟲 | `shinsa_tori/` |
| `poetry run scrapy crawl <名稱>` | 執行一支爬蟲 | `shinsa_tori/` |
| `poetry run python main.py <地區>` | 執行資料流程的第 2～4 階段：`chiba`、`fukuoka`、`hokkaido` | 專案根目錄 |
| `poetry run python main.py --all` | 依序執行以上三個地區 | 專案根目錄 |

直接寫入資料庫的爬蟲，執行 `scrapy crawl` 就會更新資料庫，請先確認 `env/.env` 指向正確的資料庫。

## 與 kyudo-tori 的關係

| 專案 | 負責 |
|---|---|
| shinsa-tori（本專案） | 擷取、整理資料並寫入資料庫 |
| [kyudo-tori](https://github.com/ckwhen/kyudo-tori) | 定義資料表結構，讀取資料庫並提供查詢網站 |

兩個專案透過同一個 PostgreSQL 資料庫交換資料。`migrations/` 是既有資料庫的升級紀錄，全新的資料庫不需要執行。

## 授權

程式碼以 [Apache License 2.0](./LICENSE) 授權。審查資訊的權利屬於各發布單位。
