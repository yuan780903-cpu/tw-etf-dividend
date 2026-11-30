# 巴菲遠不負責任財富系統

台股 ETF 配息、個股選股、大盤儀表板、總經與退休規劃的一站式網站（付費會員制）。資料每天自動更新，盤中有即時報價與雲端推播。

網站：https://yuan780903-cpu.github.io/tw-etf-dividend/

## 結構

| 位置 | 用途 |
|---|---|
| `index.html` | 整個網站（單一檔案，讀 `data/*.json`；部分功能即時向證交所／Yahoo／FinMind 抓資料） |
| `sw.js`、`manifest.webmanifest`、圖示、`logos/` | PWA 與推播通知；`logos/` 是 12 個月節日 logo（`tools/gen_logos.py` 產生） |
| `data/` | 每日更新產生的資料。頂層 `*.json` 給網站讀；子資料夾多為更新腳本的中間資料與歷史紀錄（不要刪） |
| `scripts/` | 每日更新腳本，入口 `update.py`；`validate.py` 做資料健康檢查，`inspect_site.py` 做每週巡檢 |
| `.github/workflows/` | `update.yml` 每日更新（台北 15:40、21:30、22:30），`inspect.yml` 每週日 10:00 巡檢＋自動修復 |
| `alert/` | Cloudflare Worker `etf-alert`：盤中雷達、盤勢摘要、台指期夜盤、總經快訊、Web Push 推播 |
| `worker/` | Cloudflare Worker `etf-update`：一鍵更新、資料過期自動補跑、PTT 資料上傳 |
| `member/` | Cloudflare Worker `etf-member`：會員登入、方案價格、折扣碼、後台設定（含手動重大事件） |
| `proxy/` | Cloudflare Worker：跨網域抓資料用的代理 |
| `tools/` | 版本號蓋章、交接包、logo 產生、PTT 本機抓取等小工具 |

## 注意

- Cloudflare 排程的星期要寫 `MON-FRI`（Cloudflare 的 1 是週日）。
- 秘密金鑰（推播私鑰、管理密碼、各種權杖）都不放在這個公開 repo。
- 詳細交接與歷次修改紀錄：桌面 `ETF月配息/交接總檔.md`。

> 試算、估價與技術分析僅供參考，不構成投資建議。
