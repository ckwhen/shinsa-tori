# 資料流程設定說明

`config.yaml` 是完整流程的設定檔，決定各地區的 PDF 表格要怎麼轉成審查資料。

目前設定了 3 個地區：千葉（`chiba`）、福岡（`fukuoka`）、北海道札幌（`hokkaido`）。

**不在這裡設定的部分**

- 爬蟲不讀這份設定。下載位置寫在 `shinsa_tori/shinsa_tori/settings.py` 的 `FILES_STORE`。
- 直接寫入資料庫的地區（東京、神奈川、石川、愛知、大阪、高知、鹿兒島）不使用這份設定。

## 檔案位置

| 階段 | 讀取 | 產出 |
|---|---|---|
| `pdf_extractor` | `downloads/full/{年}_{地區}_{網址雜湊}.pdf` | `downloads/raw/`，與 PDF 同名的 `.csv` |
| `raw_data_transformer` | `downloads/raw/{年}_{地區}_{網址雜湊}.csv` | `outputs/{年}_{地區}_shinsas.csv` |
| `clean_data_loader` | `outputs/*_shinsas.csv` | 資料庫 |

以上路徑都在 `shinsa_tori/` 底下。設定裡的路徑以專案根目錄為起點，所以請在根目錄執行。

## global：共用路徑

| 名稱 | 目前的值 | 用途 |
|---|---|---|
| `input_folder` | `./shinsa_tori/downloads` | 下載資料夾，`pdf_extractor` 會讀取其中的 `full/`，並寫入 `raw/` |
| `raw_folder` | `./shinsa_tori/downloads/raw` | 擷取出的 CSV，`raw_data_transformer` 從這裡讀取 |
| `output_folder` | `./shinsa_tori/outputs` | 整理後的 CSV，`clean_data_loader` 從這裡讀取 |

各地區用 YAML 錨點（`*base_input`、`*base_raw`、`*base_output`）引用這些路徑，不要各自寫死。

## 地區設定

每個地區是一個頂層名稱，例如 `chiba:`。

| 名稱 | 說明 |
|---|---|
| `federation_name` | 連盟的日文名稱，必須與資料庫 `federations.name` 完全相同 |
| `extract.download_folder` | 固定使用 `*base_input` |
| `transform` | 整理規則，見下表 |

### transform

PDF 表格擷取後，欄位依序叫做 `col_0`～`col_9`。

| 名稱 | 預設 | 說明 |
|---|---|---|
| `input_folder` | 無，必須設定 | 固定使用 `*base_raw` |
| `output_folder` | 無，必須設定 | 固定使用 `*base_output` |
| `date_extract_type` | 無，必須設定 | 日期格式，見下方 |
| `ffill_columns` | `[]` | 需要向下填補的欄位，用來補齊跨列合併的儲存格。使用 `col_N` 名稱 |
| `shinsa_columns_map` | `{}` | 把 `col_N` 改成標準名稱：`name`、`location`、`start_at`，或 `month` 和 `day` |
| `allow_keywords` | `[]` | 只保留包含任一關鍵字的列；空白代表全部保留 |
| `ignore_keywords` | `[]` | 移除包含任一關鍵字的列，在 `allow_keywords` 之後執行 |
| `note_columns_map` | `{}` | 要放進備註的欄位與標籤，例如 `col_4: "支部締切"`。已改名的欄位使用新名稱 |
| `ranks_setup` | `{}` | 段位規則，見下方 |

關鍵字會比對整列的所有欄位，並當成正規表示式處理，因此 `(`、`.` 等符號需要跳脫。

### date_extract_type

| 值 | 適用格式 | 需要的欄位 |
|---|---|---|
| `combined_text` | 月日在同一格，例如 `4月19日 (日)` | `start_at` |
| `split_columns` | 月、日分成兩格 | `month` 和 `day` |

年份來自檔名，並依日本年度計算：1～3 月算隔年。

### ranks_setup

| 名稱 | 說明 |
|---|---|
| `source_column` | 含有段位文字的欄位，使用改名後的名稱 |
| `text_regexs` | 從文字中取出段位部分的正規表示式，依序嘗試，第一個符合的優先；都不符合時使用整段文字。用 `(?P<ranks_text>...)` 標出要取的部分 |
| `parse_type` | 解析方式，見下表 |

| `parse_type` | 適用格式 | 例子 | 結果 |
|---|---|---|---|
| `peer_to_peer` | 逐一列出 | `無指定・初段・参段` | 無指定、初段、参段 |
| `range` | 一個範圍 | `初段〜参段` | 初段、弐段、参段 |
| `hybrid` | 列出與範圍混用 | `無指定・弐段〜四段` | 無指定、弐段、参段、四段 |

- **支援的段位**：無指定、初段、弐段、参段、四段、五段，以及簡寫「無、初、弐、参、四、五」。「二段」「三段」和六段以上不支援。
- **範圍符號**：`~`、`～`、`〜`、`-`。
- **級**：併入「無指定」。原文只寫級、沒有寫無指定時會警告。
- **無法辨識的文字**：不猜測，略過並寫入警告。完全沒有可辨識的段位時留空。

## 新增地區

1. 爬蟲輸出 `DocumentItem`，`title` 使用地區名稱，例如 `chiba`。
2. 在 `config.yaml` 新增同名的設定。
3. 把名稱加入 `main.py` 的 `PREFECTURES`，`--all` 才會執行。

## 範例

福岡的完整設定：

```yaml
global:
  input_folder: &base_input "./shinsa_tori/downloads"
  raw_folder: &base_raw "./shinsa_tori/downloads/raw"
  output_folder: &base_output "./shinsa_tori/outputs"

fukuoka:
  federation_name: "福岡県弓道連盟"
  extract:
    download_folder: *base_input

  transform:
    input_folder: *base_raw
    output_folder: *base_output
    date_extract_type: "split_columns"
    allow_keywords:
      - "地方審査"
    ignore_keywords:
      - "地方審査練習"
    ffill_columns:
      - "col_0"
    shinsa_columns_map:
      col_0: "month"
      col_1: "day"
      col_3: "name"
      col_4: "location"
    ranks_setup:
      source_column: "name"
      parse_type: "range"
      text_regexs:
        - '[\((]?(?P<ranks_text>[^()（）]*[~～〜\-][^()（）]*)[\))]'
```
