#!/usr/bin/env python3
"""Backup Antigravity conversation(s) to offline archive + readable Markdown."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

# --- Inlined human-readable Traditional Chinese logger (stdout + optional --logfile, no RFC 5424) ---
import datetime as _hl_dt
from typing import Any as _hl_Any, Iterable as _hl_Iterable, Mapping as _hl_Mapping

_HL_LEVEL_ORDER = {
    "debug": 10,
    "info": 20,
    "ok": 20,
    "skip": 20,
    "notice": 20,
    "summary": 20,
    "warning": 30,
    "warn": 30,
    "error": 40,
    "err": 40,
    "crit": 50,
    "critical": 50,
}
_HL_LEVEL_CHOICES = ("debug", "info", "notice", "warning", "error", "crit")
_HL_TAG_MAP = {
    "debug": "[DEBUG]",
    "info": "[INFO]",
    "notice": "[INFO]",
    "ok": "[OK]",
    "skip": "[SKIP]",
    "warning": "[WARNING]",
    "warn": "[WARNING]",
    "error": "[ERROR]",
    "err": "[ERROR]",
    "crit": "[ERROR]",
    "critical": "[ERROR]",
    "summary": "[SUMMARY]",
}
_HL_NL_RE = re.compile(r"[\r\n\x00]+")


def _hl_now_ts() -> str:
    return _hl_dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")


def _hl_file_stamp() -> str:
    return _hl_dt.datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")


class HumanLogger:
    """Plain-text Traditional Chinese logger mirroring stdout and optional --logfile."""

    def __init__(
        self,
        app_name: str,
        *,
        min_level: str = "info",
        secrets: _hl_Iterable[str] = (),
        stream: _hl_Any = None,
    ) -> None:
        self.app_name = str(app_name or Path(sys.argv[0]).stem or "app")
        self.min_level = _HL_LEVEL_ORDER.get(str(min_level).strip().lower(), 20)
        self._secrets: list[str] = []
        self._stream = stream
        self._console_enabled = True
        self._log_file: _hl_Any = None
        self.log_path: Path | None = None
        self._start_stamp = _hl_file_stamp()
        for sec in secrets:
            self.register_secret(sec)

    def set_level(self, level: str) -> None:
        key = str(level).strip().lower()
        if key not in _HL_LEVEL_ORDER:
            raise ValueError(f"不支援的日誌等級：{level!r}")
        self.min_level = _HL_LEVEL_ORDER[key]

    def set_console_enabled(self, enabled: bool) -> None:
        self._console_enabled = bool(enabled)

    def register_secret(self, secret: str | None) -> None:
        if not secret:
            return
        s = str(secret).strip()
        if len(s) >= 4 and s not in self._secrets:
            self._secrets.append(s)

    def _redact(self, text: str) -> str:
        out = text
        for sec in self._secrets:
            if sec in out:
                out = out.replace(sec, "<REDACTED>")
        return out

    def _resolve_log_path(self, template: str) -> Path:
        prog = Path(sys.argv[0]).stem or self.app_name
        expanded = str(template).replace("{program}", prog).replace("{timestamp}", self._start_stamp)
        return Path(expanded).expanduser()

    def configure_logfile(self, template: str | Path | None) -> Path | None:
        if not template or not str(template).strip():
            return None
        path = self._resolve_log_path(str(template))
        try:
            if path.parent and str(path.parent) not in ("", "."):
                path.parent.mkdir(parents=True, exist_ok=True)
            self._log_file = path.open("a", encoding="utf-8", buffering=1)
            self.log_path = path
            return path
        except OSError as exc:
            err_line = f"{_hl_now_ts()} [ERROR] 無法建立或寫入日誌檔：{path}（{exc}）"
            target = self._stream if self._stream is not None else sys.stdout
            target.write(err_line + "\n")
            if hasattr(target, "flush"):
                target.flush()
            raise SystemExit(2)

    def close(self) -> None:
        if self._log_file is not None:
            try:
                self._log_file.close()
            except OSError:
                pass
            self._log_file = None

    def _write_block(self, text: str) -> None:
        payload = text + "\n"
        if self._console_enabled:
            target = self._stream if self._stream is not None else sys.stdout
            target.write(payload)
            if hasattr(target, "flush"):
                target.flush()
        if self._log_file is not None:
            try:
                self._log_file.write(payload)
                self._log_file.flush()
            except OSError:
                pass

    def emit(self, level: str, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        key = str(level).strip().lower()
        if _HL_LEVEL_ORDER.get(key, 20) < self.min_level:
            return
        tag = _HL_TAG_MAP.get(key, "[INFO]")
        clean_msg = self._redact(_HL_NL_RE.sub(" ", str(message)).strip())
        self._write_block(f"{_hl_now_ts()} {tag} {clean_msg}")

    def summary(self, title: str, lines: _hl_Iterable[str], *, level: str = "summary") -> None:
        key = str(level).strip().lower()
        if _HL_LEVEL_ORDER.get(key, 20) < self.min_level:
            return
        tag = _HL_TAG_MAP.get(key, "[SUMMARY]")
        clean_title = self._redact(_HL_NL_RE.sub(" ", str(title)).strip())
        body = [f"  {self._redact(_HL_NL_RE.sub(' ', str(ln)).rstrip())}" for ln in lines if str(ln).strip()]
        block = "\n".join([f"{_hl_now_ts()} {tag} {clean_title}"] + body)
        self._write_block(block)

    def debug(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("debug", message)

    def info(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("info", message)

    def ok(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("ok", message)

    def skip(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("skip", message)

    def notice(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("notice", message)

    def warning(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("warning", message)

    def error(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("error", message)

    def critical(self, message: str, *, msgid: str = "-", sd: _hl_Mapping[str, _hl_Any] | None = None) -> None:
        self.emit("critical", message)


def add_log_level_arg(parser: _hl_Any, default: str = "info") -> None:
    """註冊繁體中文 --log-level 與 --logfile 參數（--help 絕不寫入日誌檔）。"""
    parser.add_argument(
        "--log-level",
        choices=_HL_LEVEL_CHOICES,
        default=default,
        help=f"主控台與日誌檔輸出等級（預設：{default}）。",
    )
    parser.add_argument(
        "--logfile",
        default=None,
        help="選填日誌檔路徑，支援 {program} 與 {timestamp}（例：logs/{program}_{timestamp}.log）；未指定則不寫檔。",
    )
# --- End inlined human-readable logger ---

LOG = HumanLogger("backup_conversation")


def resolve_default_brain_dir() -> Path:
    """Resolve the default Antigravity brain directory without hardcoded host paths."""
    env_brain = os.environ.get("ANTIGRAVITY_BRAIN_DIR", "").strip()
    if env_brain:
        return Path(env_brain).expanduser()

    env_app_data = os.environ.get("ANTIGRAVITY_APP_DATA_DIR", "").strip()
    if env_app_data:
        return Path(env_app_data).expanduser() / "brain"

    home = Path.home()
    candidates = (
        home / ".gemini" / "antigravity-cli" / "brain",
        home / ".gemini" / "antigravity" / "brain",
    )
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


def resolve_default_dest_dir() -> Path:
    """Resolve the default backup destination directory."""
    env_dest = os.environ.get("ANTIGRAVITY_BACKUP_DIR", "").strip()
    if env_dest:
        return Path(env_dest).expanduser()
    return Path(__file__).resolve().parent / "ConversationBackup"


def resolve_default_global_agents() -> Path:
    """Resolve the global AGENTS.md path without hardcoded host paths."""
    env_agents = os.environ.get("ANTIGRAVITY_GLOBAL_AGENTS", "").strip()
    if env_agents:
        return Path(env_agents).expanduser()

    candidates: list[Path] = []
    env_app_data = os.environ.get("ANTIGRAVITY_APP_DATA_DIR", "").strip()
    if env_app_data:
        candidates.append(Path(env_app_data).expanduser().parent / "config" / "AGENTS.md")
    candidates.append(Path.home() / ".gemini" / "config" / "AGENTS.md")

    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


DEFAULT_BRAIN_DIR = resolve_default_brain_dir()
DEFAULT_DEST_DIR = resolve_default_dest_dir()

USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
UNSAFE_PATH_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def fetch_conversation_names() -> dict[str, str]:
    """Query ConversationService for {conversation_id: display_name}."""
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip().rstrip("/")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if csrf:
        LOG.register_secret(csrf)
    if not ls_addr or not csrf:
        return {}

    base_url = ls_addr if ls_addr.startswith(("http://", "https://")) else f"http://{ls_addr}"
    url = f"{base_url}/product.v1.ConversationService/ListConversations"
    headers = {
        "Content-Type": "application/json",
        "Connect-Protocol-Version": "1",
        "x-antigravity-csrf-token": csrf,
    }
    names: dict[str, str] = {}
    page_token = ""

    while True:
        payload: dict = {"pageSize": 100, "includeArchived": True}
        if page_token:
            payload["pageToken"] = page_token
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            break

        for conv in data.get("conversations", []):
            cid = conv.get("id", "")
            if not cid:
                continue
            title = (conv.get("annotations") or {}).get("title") or ""
            summary = (conv.get("state") or {}).get("summary") or ""
            name = (title or summary).strip()
            if name:
                names[cid] = name

        page_token = data.get("nextPageToken") or ""
        if not page_token:
            break

    return names


def sanitize_name(name: str, max_len: int = 60) -> str:
    cleaned = UNSAFE_PATH_RE.sub("_", name.strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = cleaned.strip("._ ")
    return cleaned[:max_len]


def resolve_conversation_dir(brain_dir: Path, conv_id: str) -> Path | None:
    """Resolve a single conversation directory safely within brain_dir."""
    if not conv_id or "/" in conv_id or "\\" in conv_id or conv_id in (".", ".."):
        return None
    base = brain_dir.resolve()
    candidate = (brain_dir / conv_id).resolve()
    if candidate.parent != base:
        return None
    return candidate


def get_transcript_path(conv_dir: Path) -> Path | None:
    logs_dir = conv_dir / ".system_generated" / "logs"
    for name in ("transcript_full.jsonl", "transcript.jsonl"):
        candidate = logs_dir / name
        if candidate.is_file():
            return candidate
    return None


def extract_user_text(raw: str) -> str:
    match = USER_REQUEST_RE.search(raw)
    if match:
        return match.group(1).strip()
    return raw.strip()


def format_tool_calls(tool_calls: list[dict]) -> str:
    lines = []
    for tc in tool_calls:
        name = tc.get("name", "unknown")
        args = tc.get("args") or tc.get("arguments") or {}
        if isinstance(args, dict):
            summary = args.get("toolSummary") or ""
            if summary:
                lines.append(f"- `{name}` — {summary}")
            else:
                lines.append(f"- `{name}`")
        else:
            lines.append(f"- `{name}`")
    return "\n".join(lines)


def render_markdown(
    conv_id: str,
    transcript_path: Path,
    include_tools: bool,
    conv_name: str = "",
) -> str:
    heading = f"# {conv_name}" if conv_name else f"# Conversation Backup: `{conv_id}`"
    out = [heading, ""]
    if conv_name:
        out.append(f"- **Conversation ID:** `{conv_id}`")
    out.extend(
        [
            f"- **Source:** `{transcript_path}`",
            f"- **Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "---",
            "",
        ]
    )

    with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            entry_type = entry.get("type", "")
            created_at = entry.get("created_at", "")
            ts = f" ({created_at})" if created_at else ""

            if entry_type == "USER_INPUT":
                content = extract_user_text(str(entry.get("content", "")))
                if not content:
                    continue
                out.append(f"## User{ts}")
                out.append("")
                out.append(content)
                out.append("")
            elif entry_type == "PLANNER_RESPONSE":
                content = str(entry.get("content") or "").strip()
                tool_calls = entry.get("tool_calls") or []
                if content:
                    out.append(f"## Assistant{ts}")
                    out.append("")
                    out.append(content)
                    out.append("")
                if include_tools and tool_calls:
                    out.append(f"<details><summary>Tool calls ({len(tool_calls)})</summary>")
                    out.append("")
                    out.append(format_tool_calls(tool_calls))
                    out.append("")
                    out.append("</details>")
                    out.append("")
            elif include_tools and entry_type == "GENERIC":
                content = str(entry.get("content") or "").strip()
                exit_code = entry.get("exit_code")
                label = f"Tool output (exit {exit_code})" if exit_code is not None else "Tool output"
                if content:
                    preview = content if len(content) <= 4000 else content[:4000] + "\n... [truncated]"
                    out.append(f"<details><summary>{label}</summary>")
                    out.append("")
                    out.append("```text")
                    out.append(preview)
                    out.append("```")
                    out.append("")
                    out.append("</details>")
                    out.append("")

    return "\n".join(out).rstrip() + "\n"


def get_conversation_preview(conv_dir: Path) -> tuple[str, str]:
    transcript = get_transcript_path(conv_dir)
    if not transcript:
        return ("", "(no transcript)")
    first_ts = ""
    first_msg = "(empty)"
    with transcript.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not first_ts:
                first_ts = str(entry.get("created_at", ""))
            if entry.get("type") == "USER_INPUT":
                text = extract_user_text(str(entry.get("content", "")))
                first_msg = " ".join(text.split())[:70]
                break
    return (first_ts, first_msg)


def list_conversations(brain_dir: Path) -> list[Path]:
    if not brain_dir.is_dir():
        return []
    return sorted(
        (
            p
            for p in brain_dir.iterdir()
            if p.is_dir() and not p.name.startswith(".") and p.name != "tempmediaStorage"
        ),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def backup_one(
    conv_dir: Path,
    dest_dir: Path,
    stamp: str,
    write_tar: bool,
    write_md: bool,
    include_tools: bool,
    conv_name: str = "",
) -> list[Path]:
    conv_id = conv_dir.name
    safe_name = sanitize_name(conv_name) if conv_name else ""
    folder_id = conv_id.upper()
    folder_name = f"{folder_id}_{safe_name}" if safe_name else folder_id
    prefix = f"{stamp}_{safe_name}" if safe_name else stamp

    target_dir = dest_dir / folder_name
    target_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    if write_tar:
        tar_path = target_dir / f"{prefix}_full.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(conv_dir, arcname=conv_id)
        created.append(tar_path)

    if write_md:
        transcript = get_transcript_path(conv_dir)
        if transcript:
            md_path = target_dir / f"{prefix}_transcript.md"
            md_text = render_markdown(
                conv_id,
                transcript,
                include_tools=include_tools,
                conv_name=conv_name,
            )
            md_path.write_text(md_text, encoding="utf-8")
            created.append(md_path)
        else:
            LOG.warning(f"找不到對話紀錄檔：{conv_id}", msgid="NO_TRANSCRIPT", sd={"conv_id": conv_id})

    return created


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def backup_global_agents(
    agents_path: Path,
    dest_dir: Path,
    stamp: str,
) -> tuple[str, Path | None]:
    """Back up global AGENTS.md into <dest>/_GLOBAL/ only when SHA-256 changed."""
    if not agents_path.is_file():
        LOG.warning(f"找不到全域設定檔：{agents_path}，略過備份")
        return ("missing", None)

    try:
        src_bytes = agents_path.read_bytes()
    except OSError as exc:
        LOG.error(f"讀取全域設定檔失敗：{agents_path}（{exc}）")
        return ("error", None)

    src_hash = _sha256_bytes(src_bytes)
    global_dir = dest_dir / "_GLOBAL"
    if global_dir.is_dir():
        existing = sorted(
            (p for p in global_dir.glob("*_AGENTS.md") if p.is_file()),
            key=lambda p: p.name,
            reverse=True,
        )
        if existing:
            latest = existing[0]
            try:
                if _sha256_bytes(latest.read_bytes()) == src_hash:
                    LOG.skip(f"全域設定 AGENTS.md 未變更（最新：{latest.name}）")
                    return ("skipped", latest)
            except OSError:
                pass

    try:
        global_dir.mkdir(parents=True, exist_ok=True)
        target_path = global_dir / f"{stamp}_AGENTS.md"
        target_path.write_bytes(src_bytes)
    except OSError as exc:
        LOG.error(f"儲存全域設定檔失敗：{global_dir}（{exc}）")
        return ("error", None)

    size = target_path.stat().st_size
    LOG.ok(f"已儲存：{target_path}（{size:,} bytes）")
    return ("saved", target_path)


def main(argv: list[str] | None = None) -> int:
    default_brain_dir = resolve_default_brain_dir()
    default_dest_dir = resolve_default_dest_dir()

    parser = argparse.ArgumentParser(
        description="將 Antigravity 對話備份為離線封存檔（.tar.gz）與可讀 Markdown 紀錄。"
    )
    parser.add_argument(
        "conversation_id",
        nargs="?",
        help="要備份的對話 ID（預設讀取環境變數 ANTIGRAVITY_CONVERSATION_ID）。",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="備份來源目錄下的所有對話（並於內容變更時一併備份全域 AGENTS.md）。",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出現有對話清單後結束（不執行備份）。",
    )
    parser.add_argument(
        "--brain-dir",
        type=Path,
        default=default_brain_dir,
        help=f"來源對話 brain 目錄（預設：{default_brain_dir}）。",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=default_dest_dir,
        help=f"備份輸出目錄（預設：{default_dest_dir}）。",
    )
    parser.add_argument(
        "--no-tar",
        action="store_true",
        help="略過產生 .tar.gz 完整封存檔。",
    )
    parser.add_argument(
        "--no-md",
        action="store_true",
        help="略過產生可讀 Markdown 紀錄檔。",
    )
    parser.add_argument(
        "--include-tools",
        action="store_true",
        help="於 Markdown 紀錄中保留可折疊的工具呼叫與輸出。",
    )
    add_log_level_arg(parser)
    args = parser.parse_args(argv)
    LOG.set_level(args.log_level)
    if args.logfile:
        LOG.configure_logfile(args.logfile)
        LOG.info(f"日誌檔：{LOG.log_path}")

    conv_names = fetch_conversation_names()

    try:
        if args.list:
            convs = list_conversations(args.brain_dir)
            if not convs:
                LOG.info(f"找不到任何對話：{args.brain_dir}")
                return 0
            lines = []
            for conv_dir in convs:
                ts, preview = get_conversation_preview(conv_dir)
                name = conv_names.get(conv_dir.name, "(無標題)")
                lines.append(f"{conv_dir.name}  {ts:<20}  {name:<22}  {preview}")
            LOG.summary(f"對話清單彙整（共 {len(convs)} 筆）", lines)
            return 0

        if args.no_tar and args.no_md:
            LOG.error("同時指定 --no-tar 與 --no-md，無任何輸出項目可執行")
            return 2

        targets: list[Path] = []
        if args.all:
            targets = list_conversations(args.brain_dir)
            if not targets:
                LOG.error(f"找不到任何對話：{args.brain_dir}")
                return 1
        else:
            conv_id = args.conversation_id or os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
            if not conv_id:
                LOG.error("請指定對話 ID、加上 --all，或設定環境變數 ANTIGRAVITY_CONVERSATION_ID")
                return 2
            conv_dir = resolve_conversation_dir(args.brain_dir, conv_id)
            if conv_dir is None or not conv_dir.is_dir():
                LOG.error(f"找不到對話目錄：{args.brain_dir / conv_id}")
                return 1
            targets = [conv_dir]

        LOG.info(f"開始備份 {len(targets)} 筆對話（目標目錄：{args.dest}）")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        total_files = 0
        total_bytes = 0
        for conv_dir in targets:
            created = backup_one(
                conv_dir=conv_dir,
                dest_dir=args.dest,
                stamp=stamp,
                write_tar=not args.no_tar,
                write_md=not args.no_md,
                include_tools=args.include_tools,
                conv_name=conv_names.get(conv_dir.name, ""),
            )
            for path in created:
                size = path.stat().st_size
                LOG.ok(f"已儲存：{path}（{size:,} bytes）")
                total_files += 1
                total_bytes += size

        global_summary_line: str | None = None
        global_failed = False
        if args.all:
            agents_path = resolve_default_global_agents()
            g_status, g_path = backup_global_agents(agents_path, args.dest, stamp)
            if g_status == "saved" and g_path is not None:
                g_size = g_path.stat().st_size
                total_files += 1
                total_bytes += g_size
                global_summary_line = f"全域設定：已備份（{g_path.name}，{g_size:,} bytes）"
            elif g_status == "skipped" and g_path is not None:
                global_summary_line = f"全域設定：未變更，略過（最新：{g_path.name}）"
            elif g_status == "missing":
                global_summary_line = f"全域設定：找不到檔案，略過（{agents_path}）"
            else:
                global_summary_line = "全域設定：備份失敗"
                global_failed = True

        summary_lines = [f"對話數量：{len(targets)} 筆"]
        if global_summary_line is not None:
            summary_lines.append(global_summary_line)
        summary_lines.extend(
            [
                f"產出檔案：{total_files} 個（合計 {total_bytes / 1024:.1f} KB）",
                f"目標目錄：{args.dest}",
            ]
        )
        LOG.summary("備份完成彙整", summary_lines)
        return 1 if global_failed else 0
    finally:
        LOG.close()


if __name__ == "__main__":
    raise SystemExit(main())
