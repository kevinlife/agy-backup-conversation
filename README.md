# agy-backup-conversation

**English** | [繁體中文](./README.zh-TW.md) | [简体中文](./README.zh-CN.md)

Back up Antigravity conversation(s) into an offline `.tar.gz` archive and a human-readable Markdown transcript (`_transcript.md`), with automatic SHA-256 deduplicated backup of global `AGENTS.md` in `--all` mode.

Zero third-party dependencies — built purely with the Python 3.10+ standard library.

---

## Features

- **Full offline archive**: Compresses the entire conversation brain directory into `<timestamp>[_<title>]_full.tar.gz` for long-term archival.
- **Readable Markdown transcript**: Parses `transcript_full.jsonl` (falling back to `transcript.jsonl`) and exports clean `User` / `Assistant` turns into `<timestamp>[_<title>]_transcript.md`.
- **Optional tool call details**: Pass `--include-tools` to include collapsible `<details>` sections for tool calls and tool outputs (long outputs are automatically truncated at 4,000 characters).
- **Single, batch, and list modes**:
  - Default (no arguments): backs up the current conversation via `$ANTIGRAVITY_CONVERSATION_ID`.
  - Positional `<conversation_id>`: backs up a specific conversation.
  - `--all`: backs up all conversations in the brain directory (automatically excludes `tempmediaStorage` and hidden directories) **and** backs up global `AGENTS.md` into `_GLOBAL/` when its SHA-256 hash differs from the latest snapshot (logs `[SKIP]` when unchanged).
  - `--list`: lists available conversations sorted by most recently modified, showing ID, timestamp, title, and first user message preview.
- **Flexible output selection**: Export Markdown only (`--no-tar`) or archive only (`--no-md`).
- **Automatic title lookup**: Queries the local Antigravity `ConversationService` when `ANTIGRAVITY_LS_ADDRESS` and `ANTIGRAVITY_CSRF_TOKEN` are set, embedding sanitized conversation titles in folder and file names (falls back gracefully to ID-only naming when offline).
- **Portable path discovery**: Automatically detects the Antigravity brain directory and global `AGENTS.md` without hardcoded host paths.
- **Human-readable Traditional Chinese logging & security**:
  - Emits plain-text timestamped logs to `stdout` (`YYYY-MM-DD HH:MM:SS [LEVEL] ...`, no JSON), using tags `[DEBUG]`, `[INFO]`, `[OK]`, `[SKIP]`, `[WARNING]`, `[ERROR]`, and multi-line `[SUMMARY]`.
  - Optional `--logfile` mirrors the exact same output to a file (supports `{program}` and `{timestamp}`, auto-creates parent directories, aborts with `[ERROR]` on permission failure; omitted = no log file written). `--help` is in Traditional Chinese and never writes log files.
  - Uses the local system timezone dynamically.
  - Automatically redacts `ANTIGRAVITY_CSRF_TOKEN` from logs.
  - Guards against path traversal in `conversation_id`.

---

## Requirements

- Python **3.10** or newer (standard library only; no `pip install` needed)

---

## Quick Start & Usage

```bash
# Back up the current conversation (uses $ANTIGRAVITY_CONVERSATION_ID)
python3 backup_conversation.py

# Back up a specific conversation by ID
python3 backup_conversation.py <conversation_id>

# Back up all conversations (excludes tempmediaStorage) + global AGENTS.md (if changed)
python3 backup_conversation.py --all

# List all available conversations without backing up
python3 backup_conversation.py --list

# Include collapsible tool calls and tool outputs in the Markdown transcript
python3 backup_conversation.py --include-tools

# Export Markdown transcript only (skip .tar.gz)
python3 backup_conversation.py --no-tar

# Export .tar.gz archive only (skip Markdown)
python3 backup_conversation.py --no-md

# Mirror console output to a timestamped log file
python3 backup_conversation.py --all --logfile "logs/{program}_{timestamp}.log"

# Specify custom brain directory, backup destination, and log level
python3 backup_conversation.py --brain-dir /path/to/brain --dest /path/to/backups --log-level debug
```

---

## CLI Options

| Option | Description |
| --- | --- |
| `conversation_id` | Target conversation ID to back up (defaults to `$ANTIGRAVITY_CONVERSATION_ID` when omitted without `--all`) |
| `--all` | Back up all conversations found in the brain directory (excludes `tempmediaStorage` and dotfiles), plus global `AGENTS.md` (SHA-256 deduplicated) |
| `--list` | List available conversations to `stdout` and exit |
| `--brain-dir PATH` | Override the source Antigravity brain directory |
| `--dest PATH` | Override the backup destination directory |
| `--no-tar` | Skip creating the `_full.tar.gz` archive |
| `--no-md` | Skip creating the `_transcript.md` Markdown file |
| `--include-tools` | Include collapsible `<details>` blocks for tool calls and outputs in Markdown |
| `--log-level LEVEL` | Log verbosity on `stdout` and `--logfile`: `debug`, `info` (default), `notice`, `warning`, `error`, `crit` |
| `--logfile PATH` | Optional log file path supporting `{program}` and `{timestamp}` (e.g. `logs/{program}_{timestamp}.log`); auto-creates parent directories. Omitted = no log file written. |

> **Note:** Setting both `--no-tar` and `--no-md` at the same time exits with an error.

---

## Environment Variables & Path Resolution

| Variable | Description |
| --- | --- |
| `ANTIGRAVITY_CONVERSATION_ID` | Default conversation ID when neither `conversation_id` nor `--all` is provided |
| `ANTIGRAVITY_BRAIN_DIR` | Highest-priority override for the default `--brain-dir` |
| `ANTIGRAVITY_APP_DATA_DIR` | Resolves `--brain-dir` to `<ANTIGRAVITY_APP_DATA_DIR>/brain` and global `AGENTS.md` to `<ANTIGRAVITY_APP_DATA_DIR>/../config/AGENTS.md` |
| `ANTIGRAVITY_GLOBAL_AGENTS` | Highest-priority override for the global `AGENTS.md` source path (used in `--all` mode) |
| `ANTIGRAVITY_BACKUP_DIR` | Override for the default `--dest` (defaults to `./ConversationBackup` next to `backup_conversation.py`) |
| `ANTIGRAVITY_LS_ADDRESS` | Local Antigravity Language Server address (`host:port` or `http(s)://...`) for fetching conversation titles |
| `ANTIGRAVITY_CSRF_TOKEN` | Local CSRF token paired with `ANTIGRAVITY_LS_ADDRESS` (automatically masked in logs) |

### Default Brain Directory Resolution Order

1. `$ANTIGRAVITY_BRAIN_DIR` (if set)
2. `$ANTIGRAVITY_APP_DATA_DIR/brain` (if set)
3. `~/.gemini/antigravity-cli/brain` (if directory exists)
4. `~/.gemini/antigravity/brain` (if directory exists)
5. Fallback to `~/.gemini/antigravity-cli/brain`

### Global `AGENTS.md` Resolution Order (`--all` only)

1. `$ANTIGRAVITY_GLOBAL_AGENTS` (if set)
2. `<ANTIGRAVITY_APP_DATA_DIR>/../config/AGENTS.md` (if exists)
3. `~/.gemini/config/AGENTS.md`

---

## Output Structure & Naming

Backups are stored under `./ConversationBackup/` by default (ignored by `.gitignore` so personal conversations and rules are never accidentally committed):

```text
ConversationBackup/
├── _GLOBAL/
│   └── <YYYYMMDD_HHMMSS>_AGENTS.md
└── <CONVERSATION_ID_UPPER>[_<sanitized_title>]/
    ├── <YYYYMMDD_HHMMSS>[_<sanitized_title>]_full.tar.gz
    └── <YYYYMMDD_HHMMSS>[_<sanitized_title>]_transcript.md
```

- `_GLOBAL/<YYYYMMDD_HHMMSS>_AGENTS.md` is created only in `--all` mode when the SHA-256 hash differs from the latest snapshot in `_GLOBAL/` (unchanged runs emit `[SKIP]` without creating duplicate files).
- Folder names use uppercase conversation IDs, optionally followed by a filesystem-safe title (max 60 characters).
- Each backup run uses a timestamp prefix (`YYYYMMDD_HHMMSS`), so repeated backups never overwrite earlier snapshots.

---

## Logging & Security

- **Unified `stdout` / `--logfile` logging**: Operational logs and `[SUMMARY]` blocks are emitted in plain-text Traditional Chinese to `stdout` and mirrored identically to `--logfile` when specified. `--help` never creates directories or writes a log file.
- **No log files by default**: Nothing extra is written to disk unless `--logfile` is explicitly passed.
- **Credential safety**: `ANTIGRAVITY_CSRF_TOKEN` is registered with the logger's redactor and replaced with `<REDACTED>` if it ever appears in log output.
- **Git safety**: `ConversationBackup/` is excluded in `.gitignore`.

---

## Testing

Quick end-to-end smoke test into a temporary directory:

```bash
TMP_DIR="$(mktemp -d)"
python3 backup_conversation.py --list
python3 backup_conversation.py --all --dest "$TMP_DIR" --include-tools
ls -la "$TMP_DIR"/*
rm -rf "$TMP_DIR"
```
