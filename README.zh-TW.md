# agy-backup-conversation

[English](./README.md) | **繁體中文** | [简体中文](./README.zh-CN.md)

將 Antigravity 對話備份為離線 `.tar.gz` 完整封存與可讀 Markdown 紀錄（`_transcript.md`）。

零第三方相依套件，完全使用 Python 3.10+ 標準函式庫實作。

---

## 操作功能

- **離線完整封存**：將整個對話 brain 目錄壓縮為 `<時間戳>[_<標題>]_full.tar.gz`，方便長期保存與遷移。
- **可讀 Markdown 對話紀錄**：自動解析 `transcript_full.jsonl`（若不存在則退回讀取 `transcript.jsonl`），整理出清晰的 `User`／`Assistant` 對話段落並輸出為 `<時間戳>[_<標題>]_transcript.md`。
- **選擇性保留工具呼叫細節**：加上 `--include-tools` 可在 Markdown 中以可折疊 `<details>` 區塊保留工具呼叫摘要與執行輸出（超長輸出自動截斷於 4,000 字元）。
- **單筆、批次與清單模式**：
  - 不帶參數（預設）：透過 `$ANTIGRAVITY_CONVERSATION_ID` 備份目前當下的對話。
  - 指定 `<conversation_id>`：備份特定對話 ID。
  - `--all`：備份 brain 目錄中的全部對話（自動排除 `tempmediaStorage` 與隱藏目錄）。
  - `--list`：依最後修改時間由新到舊列出所有對話，顯示 ID、建立時間、標題與首則提問預覽。
- **彈性輸出格式**：可透過 `--no-tar` 僅輸出 Markdown，或透過 `--no-md` 僅產出 `.tar.gz` 封存檔。
- **自動取得對話標題**：當環境中存在 `ANTIGRAVITY_LS_ADDRESS` 與 `ANTIGRAVITY_CSRF_TOKEN` 時，會查詢本機 `ConversationService` 並將清理後的對話標題帶入資料夾與檔名；若離線或無法連線則優雅退回僅使用 ID 命名。
- **跨環境自動偵測路徑**：不寫死任何主機專屬路徑，自動依環境變數與 `~/.gemini/...` 尋找 brain 目錄。
- **RFC 5424 主控台日誌與安全防護**：
  - 嚴格僅輸出單行 RFC 5424 格式日誌至 `stderr`（不寫任何 log 檔），讓 `--list` 的 `stdout` 輸出保持乾淨。
  - 動態讀取系統本機時區偏移量。
  - 自動將 `ANTIGRAVITY_CSRF_TOKEN` 註冊至日誌遮罩，避免內部憑證外洩。
  - 對 `conversation_id` 進行路徑穿越防護（阻擋 `../` 等非法路徑）。

---

## 系統需求

- Python **3.10** 或以上版本（僅需標準函式庫，無須安裝任何外部套件）

---

## 快速開始與使用說明

```bash
# 備份目前當下的對話（自動讀取 $ANTIGRAVITY_CONVERSATION_ID）
python3 backup_conversation.py

# 指定備份單一對話 ID
python3 backup_conversation.py <conversation_id>

# 備份全部對話（自動排除 tempmediaStorage）
python3 backup_conversation.py --all

# 列出現有對話清單（不執行備份）
python3 backup_conversation.py --list

# 於 Markdown 中保留可折疊的工具呼叫與執行輸出
python3 backup_conversation.py --include-tools

# 僅輸出 Markdown 紀錄（略過 .tar.gz）
python3 backup_conversation.py --no-tar

# 僅產出 .tar.gz 完整封存（略過 Markdown）
python3 backup_conversation.py --no-md

# 自訂來源 brain 目錄、備份目的目錄與日誌等級
python3 backup_conversation.py --brain-dir /path/to/brain --dest /path/to/backups --log-level debug
```

---

## 命令列參數（CLI Options）

| 參數 | 說明 |
| --- | --- |
| `conversation_id` | 要備份的對話 ID（未指定且未帶 `--all` 時，預設讀取 `$ANTIGRAVITY_CONVERSATION_ID`） |
| `--all` | 備份 brain 目錄中的所有對話（自動排除 `tempmediaStorage` 與隱藏目錄） |
| `--list` | 列出所有可用對話至 `stdout` 後結束 |
| `--brain-dir PATH` | 指定來源 Antigravity brain 目錄 |
| `--dest PATH` | 指定備份輸出目的目錄 |
| `--no-tar` | 略過建立 `_full.tar.gz` 壓縮封存檔 |
| `--no-md` | 略過建立 `_transcript.md` Markdown 紀錄檔 |
| `--include-tools` | 在 Markdown 中加入可折疊的 `<details>` 工具呼叫與輸出區塊 |
| `--log-level LEVEL` | 設定 `stderr` 的 RFC 5424 日誌等級：`debug`、`info`（預設）、`notice`、`warning`、`error`、`crit` |

> **注意**：不可同時啟用 `--no-tar` 與 `--no-md`，否則會回報參數錯誤。

---

## 環境變數與路徑解析規則

| 環境變數 | 說明 |
| --- | --- |
| `ANTIGRAVITY_CONVERSATION_ID` | 未傳入 `conversation_id` 且未帶 `--all` 時的預設對話 ID |
| `ANTIGRAVITY_BRAIN_DIR` | 最高優先權的預設 `--brain-dir` 覆寫路徑 |
| `ANTIGRAVITY_APP_DATA_DIR` | 當未設定 `ANTIGRAVITY_BRAIN_DIR` 時，自動使用 `<ANTIGRAVITY_APP_DATA_DIR>/brain` |
| `ANTIGRAVITY_BACKUP_DIR` | 預設 `--dest` 覆寫路徑（未設定時為腳本同層的 `./ConversationBackup`） |
| `ANTIGRAVITY_LS_ADDRESS` | 本機 Antigravity Language Server 位址（支援 `host:port` 或 `http(s)://...`），用於查詢對話標題 |
| `ANTIGRAVITY_CSRF_TOKEN` | 搭配 `ANTIGRAVITY_LS_ADDRESS` 使用的本機 CSRF token（日誌會自動遮罩） |

### 預設 Brain 目錄解析優先順序

1. `$ANTIGRAVITY_BRAIN_DIR`（若有設定）
2. `$ANTIGRAVITY_APP_DATA_DIR/brain`（若有設定）
3. `~/.gemini/antigravity-cli/brain`（若目錄存在）
4. `~/.gemini/antigravity/brain`（若目錄存在）
5. 退回預設值 `~/.gemini/antigravity-cli/brain`

---

## 輸出目錄結構與命名規則

預設會輸出至腳本所在目錄下的 `./ConversationBackup/`（已加入 `.gitignore`，避免誤將個人對話紀錄提交至 Git）：

```text
ConversationBackup/
└── <CONVERSATION_ID_大寫>[_<清理後標題>]/
    ├── <YYYYMMDD_HHMMSS>[_<清理後標題>]_full.tar.gz
    └── <YYYYMMDD_HHMMSS>[_<清理後標題>]_transcript.md
```

- 對話資料夾名稱採用大寫 Conversation ID，若取到標題則附加清理過非法字元的標題（最長 60 字元）。
- 每次執行都會加上時間戳前綴（`YYYYMMDD_HHMMSS`），重複備份同一對話不會覆蓋舊版快照。

---

## 日誌與安全說明

- **stderr / stdout 分離**：執行過程的 RFC 5424 單行日誌僅輸出至 `stderr`；`--list` 結果僅輸出至 `stdout`，方便管線處理或腳本串接。
- **不產生 log 檔**：除指定的備份封存與 Markdown 檔外，不會額外寫入任何日誌檔案。
- **憑證保護**：`ANTIGRAVITY_CSRF_TOKEN` 會自動向日誌系統註冊，若出現在任何日誌欄位中將替換為 `<REDACTED>`。
- **Git 安全**：`.gitignore` 已預設排除 `ConversationBackup/`。

---

## 測試方式

執行內建單元測試：

```bash
python3 -m unittest discover -s tests -v
```

快速實機 Smoke Test（輸出至暫存目錄並於測試後清除）：

```bash
TMP_DIR="$(mktemp -d)"
python3 backup_conversation.py --list
python3 backup_conversation.py --dest "$TMP_DIR" --include-tools
ls -la "$TMP_DIR"/*
rm -rf "$TMP_DIR"
```
