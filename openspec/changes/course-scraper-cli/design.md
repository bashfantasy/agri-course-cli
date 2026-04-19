# 課程爬蟲 CLI 設計文件

## 概覽

基於 Python CLI 架構，使用 httpx + BeautifulSoup4 進行網頁爬取，SQLite 作為持久化儲存，python-telegram-bot 進行訊息推播。

## 技術決策

### 爬蟲策略：httpx + BeautifulSoup（非瀏覽器自動化）

目標網站的課程清單 API 和明細頁面皆為伺服器端渲染的 HTML，透過簡單的 HTTP GET 即可取得完整內容，不需要 JavaScript 執行環境。因此選用輕量的 httpx + BeautifulSoup 方案，避免 Playwright/Selenium 的額外依賴與效能開銷。

### 僅抓新課程明細的策略

每次 scrape 時：
1. 先抓取全部課程清單（所有分頁），更新 courses 表
2. 比對資料庫中 course_details 表，僅對不存在明細的新課程抓取明細頁
3. 這樣可大幅減少不必要的 HTTP 請求

### 資料庫設計：兩張表分離

將課程清單（courses）與課程明細（course_details）分為兩張表：
- courses 表包含清單頁可取得的基本資訊 + 通知狀態
- course_details 表包含明細頁的詳細資訊
- 以 course_no 作為外鍵關聯

## 模組架構

```
src/agri_course/
├── __init__.py      # 版本號
├── cli.py           # Click 命令群組入口
├── scraper.py       # 爬蟲邏輯（HTTP 請求 + HTML 解析）
├── database.py      # SQLite CRUD 操作
├── telegram.py      # Telegram Bot API 封裝
└── models.py        # dataclass 資料模型
```

### 模組職責

#### models.py
- 定義 `Course` dataclass：對應課程清單表格中的一行資料
- 定義 `CourseDetail` dataclass：對應課程明細頁面的所有欄位
- 純資料結構，不包含業務邏輯

#### database.py
- `DB_PATH = "data/courses.db"`：資料庫檔案路徑常數
- `init_db()`：建立資料庫檔案與兩張表（courses, course_details），使用 `IF NOT EXISTS` 確保冪等
- `upsert_course(course: Course)`：INSERT OR REPLACE 課程清單資料
- `upsert_course_detail(detail: CourseDetail)`：INSERT OR REPLACE 課程明細資料
- `get_existing_detail_ids() -> set[str]`：回傳已有明細的 course_no 集合（用於增量爬取判斷）
- `get_unnotified_courses() -> list[tuple[Course, CourseDetail]]`：查詢 notified=0 的課程，JOIN 明細
- `mark_as_notified(course_no: str)`：將指定課程的 notified 設為 1
- `list_courses() -> list[Course]`：查詢所有課程

#### scraper.py
- `BASE_URL = "https://pesticide.aphia.gov.tw"`
- `LIST_URL`：固定查詢參數的課程清單 API URL
- `DETAIL_URL_TEMPLATE`：明細頁 URL 範本
- `fetch_course_list() -> list[Course]`：
  - 使用 httpx.get 抓取清單 API（pagesize=100）
  - 自動翻頁直到沒有更多資料
  - 用 BeautifulSoup 解析每個 `<tr class="select-this">` 中的 10 個 `<td>`
  - 從第一個 `<td>` 中的 `<a href>` 提取 CA_NO
  - 回傳 Course 物件列表
- `fetch_course_detail(course_no: str) -> CourseDetail`：
  - 抓取明細頁面
  - 用 BeautifulSoup 解析 `<th>` / `<td>` 配對
  - 回傳 CourseDetail 物件

#### telegram.py
- `send_course_notification(bot_token: str, chat_id: str, course: Course, detail: CourseDetail) -> bool`：
  - 組合格式化訊息（含課程名稱、日期、地點、聯絡人、連結）
  - 使用 python-telegram-bot 的 Bot.send_message 發送
  - 使用 MarkdownV2 格式
  - 成功回傳 True，失敗回傳 False 並 log 錯誤

#### cli.py
- 使用 click.group() 建立命令群組
- 使用 python-dotenv 從 .env 載入環境變數
- 四個子命令：
  - `scrape`：爬取 → 存入 DB
  - `notify`：查詢未通知 → 發送 Telegram → 標記已通知
  - `list`：查詢並顯示課程清單
  - `run`：依序執行 scrape + notify

## 資料庫 Schema

```sql
CREATE TABLE IF NOT EXISTS courses (
    course_no    TEXT PRIMARY KEY,
    class_date   TEXT,
    class_name   TEXT,
    credit_hours TEXT,
    district     TEXT,
    organizer    TEXT,
    status       TEXT,
    max_enroll   INTEGER,
    curr_enroll  INTEGER,
    eligibility  TEXT,
    notified     INTEGER DEFAULT 0,
    created_at   TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at   TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS course_details (
    course_no         TEXT PRIMARY KEY,
    organizer         TEXT,
    class_date        TEXT,
    class_hours       TEXT,
    location          TEXT,
    contact_name      TEXT,
    contact_phone     TEXT,
    contact_email     TEXT,
    reg_deadline      TEXT,
    max_enroll        TEXT,
    eligibility       TEXT,
    course_content    TEXT,
    approval_status   TEXT,
    credit_hours      TEXT,
    is_gov_training   TEXT,
    created_at        TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (course_no) REFERENCES courses(course_no)
);
```

## Telegram 訊息格式

```
📚 新課程通知

📋 課程名稱: {class_name}
📅 舉辦日期: {class_date}
📍 上課地點: {location}
🏢 辦理單位: {organizer}
⏱ 認證時數: {credit_hours}
👤 聯絡人: {contact_name}
📞 電話: {contact_phone}
📧 Email: {contact_email}
📝 報名截止: {reg_deadline}
👥 人數上限: {max_enroll}
📌 報名資格: {eligibility}

🔗 詳細資訊: https://pesticide.aphia.gov.tw/information/Class/ClassContent/?CA_NO={course_no}
```

## 錯誤處理

- 網路請求失敗：httpx.HTTPError → 記錄 log 並重試一次 → 仍失敗則跳過該課程
- HTML 解析失敗：記錄 log 並跳過該課程
- Telegram 發送失敗：記錄 log 但不標記為已通知（下次重發）
- 資料庫操作失敗：拋出異常中止程式
