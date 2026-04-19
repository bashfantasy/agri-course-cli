# course-scraper-cli

Type: Feature

## Why

農藥管理人員需要定期關注訓練課程公告，目前只能透過手動瀏覽農藥資訊服務網查看最新課程資訊。我們需要一個自動化工具來爬取課程清單與明細、持久化儲存至資料庫，並透過 Telegram Bot 主動推播新課程通知，以降低人工巡查成本並避免遺漏重要課程。

## What Changes

建立一個 Python CLI 工具，具備以下功能：

1. **課程爬蟲**：透過 HTTP 請求抓取農藥資訊服務網的訓練課程清單（中部/雲林縣/已核准）和課程明細頁面，解析 HTML 並提取結構化資料
2. **資料持久化**：使用 SQLite 儲存課程清單與明細，以課程編號（CA_NO）為主鍵進行 upsert 操作
3. **Telegram 通知**：將尚未通知的新課程以格式化訊息發送至 Telegram Bot，發送後標記為已通知
4. **課程查詢**：提供 CLI 命令查詢資料庫中的課程清單

## Non-Goals

- 不做課程的線上報名功能
- 不做網頁 UI，僅限 CLI 操作
- 不支援多區域/多地點篩選（固定為中部/雲林縣）
- 不做排程功能（交由外部 cron 處理）

## Capabilities

### New Capabilities

- `course-scraping`: 爬取課程清單 API 與課程明細頁面，解析 HTML 表格並提取結構化資料
- `data-persistence`: 使用 SQLite 儲存課程清單與明細，支援 upsert 與通知狀態追蹤
- `telegram-notification`: 將新課程資訊格式化後發送至 Telegram Bot，避免重複通知
- `course-listing`: 提供 CLI 查詢已儲存的課程清單

## Impact

- Affected specs: `course-scraper`（新 spec）
- Affected code:
  - `pyproject.toml`（新增）
  - `src/agri_course/__init__.py`（新增）
  - `src/agri_course/models.py`（新增）
  - `src/agri_course/database.py`（新增）
  - `src/agri_course/scraper.py`（新增）
  - `src/agri_course/telegram.py`（新增）
  - `src/agri_course/cli.py`（新增）
  - `.env.example`（新增）
