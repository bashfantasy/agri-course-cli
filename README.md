# agri-course

農藥管理人員訓練課程爬蟲與 Telegram 通知 CLI 工具。

## 功能

- 爬取農藥資訊服務網的訓練課程清單與明細
- 儲存至 SQLite 資料庫
- 透過 Telegram Bot 發送新課程通知
- 查詢已儲存的課程清單

## 安裝

```bash
uv sync
```

## 使用方式

```bash
# 爬取課程資料
agri-course scrape

# 查詢課程清單
agri-course list

# 發送 Telegram 通知
agri-course notify

# 一次執行爬取與通知
agri-course run
```

## 環境設定

複製 `.env.example` 為 `.env` 並填入 Telegram Bot 資訊：

```bash
cp .env.example .env
```
