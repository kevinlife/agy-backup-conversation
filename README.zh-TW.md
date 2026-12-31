# agy-backup-conversation

[English](./README.md) | **繁體中文** | [简体中文](./README.zh-CN.md)

將 Antigravity 對話備份為離線 `.tar.gz` 完整封存與可讀 Markdown 紀錄（`_transcript.md`），並於 `--all` 模式自動以 SHA-256 內容比對備份全域 `AGENTS.md`。

零第三方相依套件，完全使用 Python 3.10+ 標準函式庫實作。

---

## 操作功能

- **離線完整封存**：將整個對話 brain 目錄壓縮為 `<時間戳>[_<標題>]_full.tar.gz`，方便長期保存與遷移。
- **可讀 Markdown 對話紀錄**：自動解析 `transcript_full.jsonl`（若不存在則退回讀取 `transcript.jsonl`），整理出清晰的 `User`／`Assistant` 對話段落並輸出為 `<時間戳>[_<標題>]_transcript.md`。
- **選擇性保留工具呼叫細節**：加上 `--include-tools` 可在 Markdown 中以可折疊 `<details>` 區塊保留工具呼叫摘要與執行輸出（超長輸出自動截斷於 4,000 字元）。
- **單筆、批次與清單模式**：
  - 不帶參數（預設）：透過 `$ANTIGRAVITY_CONVERSATION_ID` 備份目前當下的對話。
  - 指定 `<conversation_id>`：備份特定對話 ID。
  - `--all`：備份 brain 目錄中的全部對話（自動排除 `tempmediaStorage` 與隱藏目錄），並自動比對全域 `AGENTS.md` 的 SHA-256 雜湊值——內容有變更才寫入 `_GLOBAL/` 新快照，未變更則印出 `[SKIP]` 略過重複備份。
  - `--list`：依最後修改時間由新到舊列出所有對話，顯示 ID、建立時間、標題與首則提問預覽。
- **彈性輸出格式**：可透過 `--no-tar` 僅輸出 Markdown，或透過 `--no-md` 僅產出 `.tar.gz` 封存檔。
- **自動取得對話標題**：當環境中存在 `ANTIGRAVITY_LS_ADDRESS` 與 `ANTIGRAVITY_CSRF_TOKEN` 時，會查詢本機 `ConversationService` 並將清理後的對話標題帶入資料夾與檔名；若離線或無法連線則優雅退回僅使用 ID 命名。
- **跨環境自動偵測路徑**：不寫死任何主機專屬路徑，自動依環境變數與 `~/.gemini/...` 尋找 brain 目錄與全域 `AGENTS.md`。
- **繁體中文純文字日誌與安全防護**：
  - 輸出人類易讀的純文字時間戳日誌至 `stdout`（`YYYY-MM-DD HH:MM:SS [LEVEL] ...`，非 JSON），支援 `[DEBUG]`、`[INFO]`、`[OK]`、`[SKIP]`、`[WARNING]`、`[ERROR]` 與多行 `[SUMMARY]`。
  - 選填 `--logfile` 可逐行鏡像寫入同一份純文字內容（支援 `{program}` 與 `{timestamp}`、自動建立父目錄、權限不足時印出 `[ERROR]` 並中止；未指定則不寫檔）。`--help` 一律為繁體中文且絕不建立或寫入日誌檔。
  - 動態讀取系統本機時區。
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

# 備份全部對話（自動排除 tempmediaStorage）＋ 全域 AGENTS.md（有變更才備份）
python3 backup_conversation.py --all

# 列出現有對話清單（不執行備份）
python3 backup_conversation.py --list

# 於 Markdown 中保留可折疊的工具呼叫與執行輸出
python3 backup_conversation.py --include-tools

# 僅輸出 Markdown 紀錄（略過 .tar.gz）
python3 backup_conversation.py --no-tar

# 僅產出 .tar.gz 完整封存（略過 Markdown）
python3 backup_conversation.py --no-md

# 同步寫入帶時間戳的純文字日誌檔
python3 backup_conversation.py --all --logfile "logs/{program}_{timestamp}.log"

# 自訂來源 brain 目錄、備份目的目錄與日誌等級
python3 backup_conversation.py --brain-dir /path/to/brain --dest /path/to/backups --log-level debug
```

---

## 命令列參數（CLI Options）

| 參數 | 說明 |
| --- | --- |
| `conversation_id` | 要備份的對話 ID（未指定且未帶 `--all` 時，預設讀取 `$ANTIGRAVITY_CONVERSATION_ID`） |
| `--all` | 備份 brain 目錄中的所有對話（自動排除 `tempmediaStorage` 與隱藏目錄），並於內容變更時一併備份全域 `AGENTS.md` |
| `--list` | 列出所有可用對話至 `stdout` 後結束 |
| `--brain-dir PATH` | 指定來源 Antigravity brain 目錄 |
| `--dest PATH` | 指定備份輸出目的目錄 |
| `--no-tar` | 略過建立 `_full.tar.gz` 壓縮封存檔 |
| `--no-md` | 略過建立 `_transcript.md` Markdown 紀錄檔 |
| `--include-tools` | 在 Markdown 中加入可折疊的 `<details>` 工具呼叫與輸出區塊 |
| `--log-level LEVEL` | 設定 `stdout` 與 `--logfile` 的日誌等級：`debug`、`info`（預設）、`notice`、`warning`、`error`、`crit` |
| `--logfile PATH` | 選填日誌檔路徑，支援 `{program}` 與 `{timestamp}`（例：`logs/{program}_{timestamp}.log`）；自動建立父目錄，未指定則不寫檔 |

> **注意**：不可同時啟用 `--no-tar` 與 `--no-md`，否則會輸出錯誤並中止。

---

## 環境變數與路徑解析規則

| 環境變數 | 說明 |
| --- | --- |
| `ANTIGRAVITY_CONVERSATION_ID` | 未傳入 `conversation_id` 且未帶 `--all` 時的預設對話 ID |
| `ANTIGRAVITY_BRAIN_DIR` | 最高優先權的預設 `--brain-dir` 覆寫路徑 |
| `ANTIGRAVITY_APP_DATA_DIR` | 自動解析 `--brain-dir` 為 `<ANTIGRAVITY_APP_DATA_DIR>/brain`，全域 `AGENTS.md` 為 `<ANTIGRAVITY_APP_DATA_DIR>/../config/AGENTS.md` |
| `ANTIGRAVITY_GLOBAL_AGENTS` | 最高優先權的全域 `AGENTS.md` 來源路徑覆寫（僅 `--all` 使用） |
| `ANTIGRAVITY_BACKUP_DIR` | 預設 `--dest` 覆寫路徑（未設定時為腳本同層的 `./ConversationBackup`） |
| `ANTIGRAVITY_LS_ADDRESS` | 本機 Antigravity Language Server 位址（支援 `host:port` 或 `http(s)://...`），用於查詢對話標題 |
| `ANTIGRAVITY_CSRF_TOKEN` | 搭配 `ANTIGRAVITY_LS_ADDRESS` 使用的本機 CSRF token（日誌會自動遮罩） |

### 預設 Brain 目錄解析優先順序

1. `$ANTIGRAVITY_BRAIN_DIR`（若有設定）
2. `$ANTIGRAVITY_APP_DATA_DIR/brain`（若有設定）
3. `~/.gemini/antigravity-cli/brain`（若目錄存在）
4. `~/.gemini/antigravity/brain`（若目錄存在）
5. 退回預設值 `~/.gemini/antigravity-cli/brain`

### 全域 `AGENTS.md` 解析優先順序（僅 `--all` 模式）

1. `$ANTIGRAVITY_GLOBAL_AGENTS`（若有設定）
2. `<ANTIGRAVITY_APP_DATA_DIR>/../config/AGENTS.md`（若檔案存在）
3. `~/.gemini/config/AGENTS.md`

---

## 輸出目錄結構與命名規則

預設會輸出至腳本所在目錄下的 `./ConversationBackup/`（已加入 `.gitignore`，避免誤將個人對話紀錄或規則提交至 Git）：

```text
ConversationBackup/
├── _GLOBAL/
│   └── <YYYYMMDD_HHMMSS>_AGENTS.md
└── <CONVERSATION_ID_大寫>[_<清理後標題>]/
    ├── <YYYYMMDD_HHMMSS>[_<清理後標題>]_full.tar.gz
    └── <YYYYMMDD_HHMMSS>[_<清理後標題>]_transcript.md
```

- `_GLOBAL/<YYYYMMDD_HHMMSS>_AGENTS.md` 僅在 `--all` 模式且 SHA-256 內容與 `_GLOBAL/` 中最新備份不同時才會寫入；內容未變更則印出 `[SKIP]`，避免產生重複快照。
- 對話資料夾名稱採用大寫 Conversation ID，若取到標題則附加清理過非法字元的標題（最長 60 字元）。
- 每次執行都會加上時間戳前綴（`YYYYMMDD_HHMMSS`），重複備份不會覆蓋舊版快照。

---

## 日誌與安全說明

- **Console 與日誌檔一致**：所有執行日誌與 `[SUMMARY]` 彙整皆以繁體中文純文字輸出至 `stdout`，指定 `--logfile` 時逐行鏡像寫入同一份內容。`--help` 絕不建立目錄或寫檔。
- **預設不寫日誌檔**：未傳入 `--logfile` 時不額外產生日誌檔案。
- **憑證保護**：`ANTIGRAVITY_CSRF_TOKEN` 會自動向日誌系統註冊，若出現在任何日誌欄位中將替換為 `<REDACTED>`。
- **Git 安全**：`.gitignore` 已預設排除 `ConversationBackup/`。

---

## 測試方式

快速實機 Smoke Test（輸出至暫存目錄並於測試後清除）：

```bash
TMP_DIR="$(mktemp -d)"
python3 backup_conversation.py --list
python3 backup_conversation.py --all --dest "$TMP_DIR" --include-tools
ls -la "$TMP_DIR"/*
rm -rf "$TMP_DIR"
```
