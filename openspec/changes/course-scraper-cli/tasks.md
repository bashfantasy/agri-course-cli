# 課程爬蟲 CLI 實作任務

## 任務列表

### 基礎建設

- [x] [P] T1: 建立 pyproject.toml 專案配置
  - 建立 `pyproject.toml`，定義專案名稱 `agri-course`、版本 `0.1.0`、Python >=3.10
  - 依賴：click>=8.1、httpx>=0.27、beautifulsoup4>=4.12、python-telegram-bot>=21.0、python-dotenv>=1.0
  - 建構後端：hatchling
  - CLI 入口點：`agri-course = "agri_course.cli:cli"`
  - hatch wheel 打包路徑：`src/agri_course`
  - 檔案：`pyproject.toml`

- [x] [P] T2: 建立 .env.example 環境變數範例
  - 建立 `.env.example`，包含 `TELEGRAM_BOT_TOKEN` 和 `TELEGRAM_CHAT_ID` 兩個空白佔位
  - 更新 `.gitignore` 加入 `.env`、`data/`、`__pycache__/`
  - 檔案：`.env.example`、`.gitignore`

- [x] [P] T3: 建立套件初始化檔案
  - 建立 `src/agri_course/__init__.py`，定義 `__version__ = "0.1.0"`
  - 檔案：`src/agri_course/__init__.py`

### 核心模組

- [x] [P] T4: 實作資料模型 models.py
  - 建立 `src/agri_course/models.py`
  - 定義 `Course` dataclass：course_no(str), class_date(str), class_name(str), credit_hours(str), district(str), organizer(str), status(str), max_enroll(int), curr_enroll(int), eligibility(str)
  - 定義 `CourseDetail` dataclass：course_no(str), organizer(str), class_date(str), class_hours(str), location(str), contact_name(str), contact_phone(str), contact_email(str), reg_deadline(str), max_enroll(str), eligibility(str), course_content(str), approval_status(str), credit_hours(str), is_gov_training(str)
  - 檔案：`src/agri_course/models.py`

- [x] T5: 實作資料庫模組 database.py
  - 建立 `src/agri_course/database.py`
  - 依賴：T4 的 Course 和 CourseDetail dataclass
  - 實作 `init_db()`：建立 `data/` 目錄，建立 courses 和 course_details 表（見 design.md Schema）
  - 實作 `upsert_course(course)`：INSERT OR REPLACE 到 courses 表，保留現有 notified 值（先查詢再決定）
  - 實作 `upsert_course_detail(detail)`：INSERT OR REPLACE 到 course_details 表
  - 實作 `get_existing_detail_ids()`：SELECT course_no FROM course_details，回傳 set
  - 實作 `get_unnotified_courses()`：SELECT JOIN courses 和 course_details WHERE notified=0
  - 實作 `mark_as_notified(course_no)`：UPDATE courses SET notified=1, updated_at=datetime('now','localtime')
  - 實作 `list_courses()`：SELECT * FROM courses ORDER BY class_date DESC
  - 額外實作 `is_course_notified()`：查詢單筆課程通知狀態
  - DB_PATH 使用 pathlib.Path("data/courses.db")
  - 使用 logging 模組記錄重要操作
  - 檔案：`src/agri_course/database.py`

- [x] T6: 實作爬蟲模組 scraper.py
  - 建立 `src/agri_course/scraper.py`
  - 依賴：T4 的 Course 和 CourseDetail dataclass
  - 實作 `fetch_course_list()`：
    - GET 請求到 `https://pesticide.aphia.gov.tw/information/Class/ClassList/`，固定參數 CD_DistrictID=2, CD_CityCode=13, CA_CheckState=3, pagesize=100
    - 第一頁加 newquery=true，後續頁用 page=N
    - 用 BeautifulSoup 找所有 `tr.select-this`，每行 11 個 td
    - td[0] 中 `a[href]` 提取 CA_NO（正則 `CA_NO=(\d+)`）
    - td[1] 空白跳過，td[2]=舉辦日期，td[3]=課程名稱，td[4]=認證時數，td[5]=上課區域，td[6]=辦理單位，td[7]=狀態，td[8]=報名人數上限(int)，td[9]=已報名人數(int)，td[10]=報名資格條件限制
    - 若該頁結果為 0 則停止翻頁
    - 請求間隔 0.5 秒
  - 實作 `fetch_course_detail(course_no)`：
    - GET 請求到明細頁面 URL
    - 用 BeautifulSoup 找 `div.inner-table` 中的 th/td 配對
    - 每個 tr 中的 th 文字對應欄位名稱，td 為值
    - 處理 th 文字中的冒號（去掉尾部「:」和「: 」）
    - 課程內容欄位保留 HTML 中的 `<BR>` 轉為換行
    - 請求超時設為 30 秒
  - 使用 logging 模組記錄爬取進度
  - 檔案：`src/agri_course/scraper.py`

- [x] T7: 實作 Telegram 通知模組 telegram.py
  - 建立 `src/agri_course/telegram.py`
  - 依賴：T4 的 Course 和 CourseDetail dataclass
  - 實作 `send_course_notification(bot_token, chat_id, course, detail)`：
    - 組合格式化訊息字串（見 design.md 訊息格式），使用 HTML parse_mode
    - 使用 `telegram.Bot(token).send_message(chat_id, text, parse_mode="HTML")` 發送
    - 使用 asyncio.run() 封裝 async API 為同步呼叫
    - 支援有/無明細的兩種訊息格式
    - 成功回傳 True，失敗記錄 error log 並回傳 False
  - 使用 logging 模組記錄發送結果
  - 檔案：`src/agri_course/telegram.py`

- [x] T8: 實作 CLI 命令 cli.py
  - 建立 `src/agri_course/cli.py`
  - 依賴：T5, T6, T7 全部完成
  - 使用 click.group() 建立 `cli` 命令群組
  - 在 cli 函數中調用 `load_dotenv()` 和 `init_db()`
  - 子命令 `scrape`：
    - 調用 fetch_course_list() 取得所有課程
    - 調用 upsert_course() 存入每筆課程
    - 調用 get_existing_detail_ids() 取得已有明細的 ID
    - 對不存在的 course_no 調用 fetch_course_detail() 並 upsert_course_detail()
    - 輸出統計：總課程數、新明細數
  - 子命令 `notify`：
    - 從環境變數讀取 TELEGRAM_BOT_TOKEN 和 TELEGRAM_CHAT_ID
    - 若缺少則印出錯誤提示並退出
    - 調用 get_unnotified_courses()
    - 對每筆調用 send_course_notification()，成功後 mark_as_notified()
    - 輸出統計：發送成功數、失敗數
  - 子命令 `list`：
    - 調用 list_courses()
    - 格式化輸出表格（課程編號、日期、名稱、時數、已通知）
  - 子命令 `run`：
    - 依序調用 scrape 和 notify 的邏輯
  - 檔案：`src/agri_course/cli.py`

### 環境驗證

- [x] T9: 安裝依賴並執行測試
  - 執行 `uv sync` 安裝依賴 ✅
  - 執行 `uv run agri-course scrape` 驗證爬蟲功能 ✅ 234 筆課程 + 234 筆明細
  - 執行 `uv run agri-course list` 驗證查詢功能 ✅ 正確輸出表格
  - 執行 `uv run agri-course notify` 驗證通知功能 ✅ Telegram 訊息發送成功
  - 確認 `data/courses.db` 正確建立且包含資料 ✅
  - 確認增量 scrape 不重複抓取明細 ✅
  - 確認 notify 僅在發送成功後才標記已通知 ✅
