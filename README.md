# 話題池(每日自動更新)

## 設定步驟
1. 建立 GitHub 專案,把本資料夾全部上傳。
2. (選用)到 Google Cloud 申請 YouTube Data API v3 金鑰(免費)。
   Settings → Secrets and variables → Actions → New secret,名稱 `YOUTUBE_API_KEY`。
   沒設定也能跑,只是少了 YouTube 這個來源。
3. Actions 分頁 → 「每日更新話題池」→ Run workflow,先手動跑一次測試。
4. 之後每天台灣早上 9 點自動更新 `topics.json`。

## 本機測試
    python scripts/fetch_topics.py
    python scripts/score_topics.py

## 注意
- 快照只保留近 15 天,資料要累積幾天排名才有意義。
- HTML 工具讀取 `topics.json`(可用 GitHub Pages 或 raw 連結)。
