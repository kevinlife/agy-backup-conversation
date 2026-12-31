# agy-backup-conversation

[English](./README.md) | [繁體中文](./README.zh-TW.md) | **简体中文**

将 Antigravity 对话备份为离线 `.tar.gz` 完整归档与可读 Markdown 记录（`_transcript.md`），并在 `--all` 模式下自动通过 SHA-256 内容比对备份全局 `AGENTS.md`。

零第三方依赖，完全基于 Python 3.10+ 标准库实现。

---

## 操作功能

- **离线完整归档**：将整个对话 brain 目录压缩为 `<时间戳>[_<标题>]_full.tar.gz`，便于长期保存与迁移。
- **可读 Markdown 对话记录**：自动解析 `transcript_full.jsonl`（若不存在则回退读取 `transcript.jsonl`），整理出清晰的 `User` / `Assistant` 对话内容并导出为 `<时间戳>[_<标题>]_transcript.md`。
- **可选保留工具调用详情**：传入 `--include-tools` 可在 Markdown 中以可折叠 `<details>` 区块保留工具调用摘要与执行输出（超长输出自动截断在 4,000 字符）。
- **单条、批量与列表模式**：
  - 不带参数（默认）：通过 `$ANTIGRAVITY_CONVERSATION_ID` 备份当前对话。
  - 指定 `<conversation_id>`：备份指定对话 ID。
  - `--all`：备份 brain 目录中的所有对话（自动排除 `tempmediaStorage` 与隐藏目录），并自动比对全局 `AGENTS.md` 的 SHA-256 哈希值——仅在内容变更时写入 `_GLOBAL/` 新快照，未变更则输出 `[SKIP]` 跳过重复备份。
  - `--list`：按最后修改时间从新到旧列出所有对话，显示 ID、创建时间、标题与首条消息预览。
- **灵活输出格式**：可通过 `--no-tar` 仅导出 Markdown，或通过 `--no-md` 仅生成 `.tar.gz` 归档文件。
- **自动获取对话标题**：当环境中存在 `ANTIGRAVITY_LS_ADDRESS` 与 `ANTIGRAVITY_CSRF_TOKEN` 时，会查询本地 `ConversationService` 并将清理后的对话标题加入文件夹和文件名；离线或无法连接时自动回退为仅使用 ID 命名。
- **跨环境自动路径检测**：不硬编码任何主机专属路径，自动依据环境变量与 `~/.gemini/...` 查找 brain 目录与全局 `AGENTS.md`。
- **纯文本日志与安全防护**：
  - 向 `stdout` 输出人类易读的纯文本时间戳日志（`YYYY-MM-DD HH:MM:SS [LEVEL] ...`，非 JSON），支持 `[DEBUG]`、`[INFO]`、`[OK]`、`[SKIP]`、`[WARNING]`、`[ERROR]` 及多行 `[SUMMARY]`。
  - 可选 `--logfile` 逐行镜像写入相同纯文本内容（支持 `{program}` 与 `{timestamp}`、自动创建父目录、权限不足时输出 `[ERROR]` 并中止；未指定则不写文件）。`--help` 绝不创建目录或写日志文件。
  - 动态使用系统本地时区。
  - 自动将 `ANTIGRAVITY_CSRF_TOKEN` 注册到日志脱敏规则，防止内部凭证泄漏。
  - 对 `conversation_id` 进行路径穿越校验（拦截 `../` 等非法路径）。

---

## 环境要求

- Python **3.10** 或更高版本（仅使用标准库，无需安装外部依赖）

---

## 快速开始与使用说明

```bash
# 备份当前对话（自动读取 $ANTIGRAVITY_CONVERSATION_ID）
python3 backup_conversation.py

# 指定备份单个对话 ID
python3 backup_conversation.py <conversation_id>

# 备份全部对话（自动排除 tempmediaStorage）＋ 全局 AGENTS.md（有变更才备份）
python3 backup_conversation.py --all

# 列出可用对话清单（不执行备份）
python3 backup_conversation.py --list

# 在 Markdown 中保留可折叠的工具调用与执行输出
python3 backup_conversation.py --include-tools

# 仅导出 Markdown 记录（跳过 .tar.gz）
python3 backup_conversation.py --no-tar

# 仅生成 .tar.gz 完整归档（跳过 Markdown）
python3 backup_conversation.py --no-md

# 同步写入带时间戳的纯文本日志文件
python3 backup_conversation.py --all --logfile "logs/{program}_{timestamp}.log"

# 自定义源 brain 目录、备份目标目录与日志级别
python3 backup_conversation.py --brain-dir /path/to/brain --dest /path/to/backups --log-level debug
```

---

## 命令行参数（CLI Options）

| 参数 | 说明 |
| --- | --- |
| `conversation_id` | 要备份的对话 ID（未指定且未传入 `--all` 时，默认读取 `$ANTIGRAVITY_CONVERSATION_ID`） |
| `--all` | 备份 brain 目录中的所有对话（自动排除 `tempmediaStorage` 与隐藏目录），并在内容变更时一并备份全局 `AGENTS.md` |
| `--list` | 将可用对话列表输出到 `stdout` 后退出 |
| `--brain-dir PATH` | 覆盖默认的源 Antigravity brain 目录 |
| `--dest PATH` | 覆盖默认的备份目标目录 |
| `--no-tar` | 跳过创建 `_full.tar.gz` 压缩归档 |
| `--no-md` | 跳过创建 `_transcript.md` Markdown 记录 |
| `--include-tools` | 在 Markdown 中包含可折叠的 `<details>` 工具调用与输出区块 |
| `--log-level LEVEL` | 设置 `stdout` 与 `--logfile` 的日志级别：`debug`、`info`（默认）、`notice`、`warning`、`error`、`crit` |
| `--logfile PATH` | 可选日志文件路径，支持 `{program}` 与 `{timestamp}`（例：`logs/{program}_{timestamp}.log`）；自动创建父目录，未指定则不写文件 |

> **注意**：不能同时指定 `--no-tar` 与 `--no-md`，否则会报错并中止。

---

## 环境变量与路径解析规则

| 环境变量 | 说明 |
| --- | --- |
| `ANTIGRAVITY_CONVERSATION_ID` | 未传入 `conversation_id` 且未使用 `--all` 时的默认对话 ID |
| `ANTIGRAVITY_BRAIN_DIR` | 最高优先级的默认 `--brain-dir` 覆盖路径 |
| `ANTIGRAVITY_APP_DATA_DIR` | 自动解析 `--brain-dir` 为 `<ANTIGRAVITY_APP_DATA_DIR>/brain`，全局 `AGENTS.md` 为 `<ANTIGRAVITY_APP_DATA_DIR>/../config/AGENTS.md` |
| `ANTIGRAVITY_GLOBAL_AGENTS` | 最高优先级的全局 `AGENTS.md` 源路径覆盖（仅 `--all` 使用） |
| `ANTIGRAVITY_BACKUP_DIR` | 覆盖默认 `--dest` 路径（未设置时默认为脚本同级的 `./ConversationBackup`） |
| `ANTIGRAVITY_LS_ADDRESS` | 本地 Antigravity Language Server 地址（支持 `host:port` 或 `http(s)://...`），用于获取对话标题 |
| `ANTIGRAVITY_CSRF_TOKEN` | 配合 `ANTIGRAVITY_LS_ADDRESS` 使用的本地 CSRF token（日志会自动脱敏） |

### 默认 Brain 目录解析优先级

1. `$ANTIGRAVITY_BRAIN_DIR`（若已设置）
2. `$ANTIGRAVITY_APP_DATA_DIR/brain`（若已设置）
3. `~/.gemini/antigravity-cli/brain`（若目录存在）
4. `~/.gemini/antigravity/brain`（若目录存在）
5. 回退至 `~/.gemini/antigravity-cli/brain`

### 全局 `AGENTS.md` 解析优先级（仅 `--all` 模式）

1. `$ANTIGRAVITY_GLOBAL_AGENTS`（若已设置）
2. `<ANTIGRAVITY_APP_DATA_DIR>/../config/AGENTS.md`（若文件存在）
3. `~/.gemini/config/AGENTS.md`

---

## 输出目录结构与命名规则

默认输出到脚本所在目录下的 `./ConversationBackup/`（已添加到 `.gitignore`，避免误将个人对话记录或规则提交至 Git）：

```text
ConversationBackup/
├── _GLOBAL/
│   └── <YYYYMMDD_HHMMSS>_AGENTS.md
└── <CONVERSATION_ID_大写>[_<清理后标题>]/
    ├── <YYYYMMDD_HHMMSS>[_<清理后标题>]_full.tar.gz
    └── <YYYYMMDD_HHMMSS>[_<清理后标题>]_transcript.md
```

- `_GLOBAL/<YYYYMMDD_HHMMSS>_AGENTS.md` 仅在 `--all` 模式且 SHA-256 内容与 `_GLOBAL/` 中最新备份不同时才会写入；未变更则输出 `[SKIP]`，避免产生重复快照。
- 对话文件夹名称使用大写 Conversation ID，获取到标题时会追加清理后的安全标题（最长 60 个字符）。
- 每次备份均带有时间戳前缀（`YYYYMMDD_HHMMSS`），重复备份不会覆盖历史快照。

---

## 日志与安全说明

- **控制台与日志文件一致**：所有运行日志与 `[SUMMARY]` 汇总均以纯文本输出到 `stdout`，指定 `--logfile` 时逐行镜像写入相同内容。`--help` 绝不创建目录或写文件。
- **默认不写日志文件**：未传入 `--logfile` 时不会额外生成日志文件。
- **凭证保护**：`ANTIGRAVITY_CSRF_TOKEN` 会自动注册到日志脱敏器，若出现在日志内容中将被替换为 `<REDACTED>`。
- **Git 安全**：`.gitignore` 已默认忽略 `ConversationBackup/`。

---

## 测试方法

快速端到端验证（备份到临时目录并在完成后清理）：

```bash
TMP_DIR="$(mktemp -d)"
python3 backup_conversation.py --list
python3 backup_conversation.py --all --dest "$TMP_DIR" --include-tools
ls -la "$TMP_DIR"/*
rm -rf "$TMP_DIR"
```
