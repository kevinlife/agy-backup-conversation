#!/usr/bin/env python3
"""Backup Antigravity conversation(s) to offline archive + readable Markdown."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

# --- Inlined RFC 5424 console logger (stderr-only, zero log files) ---
import datetime as _sl_dt
import socket as _sl_socket
from typing import Any as _sl_Any, Iterable as _sl_Iterable, Mapping as _sl_Mapping

_SL_SEV_EMERG, _SL_SEV_ALERT, _SL_SEV_CRIT, _SL_SEV_ERR = 0, 1, 2, 3
_SL_SEV_WARNING, _SL_SEV_NOTICE, _SL_SEV_INFO, _SL_SEV_DEBUG = 4, 5, 6, 7
_SL_SEV_NAMES = {0: "EMERG", 1: "ALERT", 2: "CRIT", 3: "ERR", 4: "WARNING", 5: "NOTICE", 6: "INFO", 7: "DEBUG"}
_SL_LEVEL_CHOICES = ("debug", "info", "notice", "warning", "error", "crit")
_SL_LEVEL_MAP = {
    "debug": 7, "info": 6, "notice": 5, "warning": 4, "warn": 4,
    "error": 3, "err": 3, "crit": 2, "critical": 2, "alert": 1, "emerg": 0,
}
_SL_PRINTUSASCII_BAD_RE = re.compile(r"[^\x21-\x7e]")
_SL_SD_NAME_BAD_RE = re.compile(r"[^\x21-\x7e]|[=\s\]\"]")
_SL_CTRL_NL_RE = re.compile(r"[\r\n\x00]+")


def _sl_parse_level(level: str | int) -> int:
    if isinstance(level, int):
        return max(_SL_SEV_EMERG, min(_SL_SEV_DEBUG, level))
    key = str(level).strip().lower()
    if key in _SL_LEVEL_MAP:
        return _SL_LEVEL_MAP[key]
    raise ValueError(f"Unsupported log level: {level!r}")


def _sl_sanitize_header_token(val: str, max_len: int) -> str:
    cleaned = _SL_PRINTUSASCII_BAD_RE.sub("_", str(val or "").strip())
    return cleaned[:max_len] if cleaned else "-"


def _sl_escape_sd_value(val: _sl_Any) -> str:
    return _SL_CTRL_NL_RE.sub(" ", str(val)).replace("\\", "\\\\").replace('"', '\\"').replace("]", "\\]")


def _sl_format_sd(sd: _sl_Mapping[str, _sl_Any] | None, sd_id: str = "ctx@32473") -> str:
    if not sd:
        return "-"
    safe_id = _SL_SD_NAME_BAD_RE.sub("_", str(sd_id))[:32] or "ctx@32473"
    parts = [
        f'{sk}="{_sl_escape_sd_value(v)}"'
        for k, v in sd.items()
        if v is not None and (sk := _SL_SD_NAME_BAD_RE.sub("_", str(k))[:32])
    ]
    return f"[{safe_id} {' '.join(parts)}]" if parts else "-"


def _sl_format_timestamp(now: _sl_dt.datetime | None = None) -> str:
    current = (now or _sl_dt.datetime.now().astimezone()).astimezone()
    offset = current.strftime("%z")
    tz_str = f"{offset[:3]}:{offset[3:]}" if len(offset) == 5 else "Z"
    return current.strftime("%Y-%m-%dT%H:%M:%S.") + f"{current.microsecond // 1000:03d}{tz_str}"


class SyslogLogger:
    """Emit RFC 5424 formatted single-line logs strictly to stderr (no files)."""

    def __init__(
        self, app_name: str, *, facility: int = 16, min_level: str | int = _SL_SEV_INFO,
        hostname: str | None = None, secrets: _sl_Iterable[str] = (), stream: _sl_Any = None,
    ) -> None:
        self.app_name = _sl_sanitize_header_token(app_name, 48)
        self.facility = max(0, min(23, int(facility)))
        self.min_level = _sl_parse_level(min_level)
        if hostname is None:
            try:
                hostname = _sl_socket.gethostname()
            except OSError:
                hostname = "-"
        self.hostname = _sl_sanitize_header_token(hostname, 255)
        self.procid = _sl_sanitize_header_token(str(os.getpid()), 128)
        self._secrets: list[str] = []
        self._stream = stream
        for sec in secrets:
            self.register_secret(sec)

    def set_level(self, level: str | int) -> None:
        self.min_level = _sl_parse_level(level)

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

    def format_line(self, severity: int, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> str:
        sev = max(_SL_SEV_EMERG, min(_SL_SEV_DEBUG, int(severity)))
        ts = _sl_format_timestamp()
        redacted_sd = {k: (self._redact(str(v)) if v is not None else None) for k, v in sd.items()} if sd else None
        clean_msg = self._redact(_SL_CTRL_NL_RE.sub(" ", str(message)).strip())
        return f"<{self.facility * 8 + sev}>1 {ts} {self.hostname} {self.app_name} {self.procid} {_sl_sanitize_header_token(msgid, 32)} {_sl_format_sd(redacted_sd)} {_SL_SEV_NAMES.get(sev, 'INFO')} {clean_msg}"

    def emit(self, severity: int, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        sev = max(_SL_SEV_EMERG, min(_SL_SEV_DEBUG, int(severity)))
        if sev > self.min_level:
            return
        target = self._stream if self._stream is not None else sys.stderr
        target.write(self.format_line(sev, message, msgid=msgid, sd=sd) + "\n")
        if hasattr(target, "flush"):
            target.flush()

    def debug(self, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        self.emit(_SL_SEV_DEBUG, message, msgid=msgid, sd=sd)

    def info(self, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        self.emit(_SL_SEV_INFO, message, msgid=msgid, sd=sd)

    def notice(self, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        self.emit(_SL_SEV_NOTICE, message, msgid=msgid, sd=sd)

    def warning(self, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        self.emit(_SL_SEV_WARNING, message, msgid=msgid, sd=sd)

    def error(self, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        self.emit(_SL_SEV_ERR, message, msgid=msgid, sd=sd)

    def critical(self, message: str, *, msgid: str = "-", sd: _sl_Mapping[str, _sl_Any] | None = None) -> None:
        self.emit(_SL_SEV_CRIT, message, msgid=msgid, sd=sd)


def add_log_level_arg(parser: _sl_Any, default: str = "info") -> None:
    """Register standard --log-level argument on an argparse.ArgumentParser."""
    parser.add_argument(
        "--log-level",
        choices=_SL_LEVEL_CHOICES,
        default=default,
        help=f"RFC 5424 console log level (stderr only, no log files; default: {default}).",
    )
# --- End inlined RFC 5424 console logger ---

LOG = SyslogLogger("backup_conversation")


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


def main(argv: list[str] | None = None) -> int:
    default_brain_dir = resolve_default_brain_dir()
    default_dest_dir = resolve_default_dest_dir()

    parser = argparse.ArgumentParser(
        description="Backup Antigravity conversation(s) to an offline folder."
    )
    parser.add_argument(
        "conversation_id",
        nargs="?",
        help="Conversation ID to back up (defaults to $ANTIGRAVITY_CONVERSATION_ID).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Back up all conversations found in the brain directory.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available conversations and exit.",
    )
    parser.add_argument(
        "--brain-dir",
        type=Path,
        default=default_brain_dir,
        help=f"Source brain directory (default: {default_brain_dir}).",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=default_dest_dir,
        help=f"Backup destination directory (default: {default_dest_dir}).",
    )
    parser.add_argument(
        "--no-tar",
        action="store_true",
        help="Skip creating the full .tar.gz archive.",
    )
    parser.add_argument(
        "--no-md",
        action="store_true",
        help="Skip creating the readable Markdown transcript.",
    )
    parser.add_argument(
        "--include-tools",
        action="store_true",
        help="Include collapsible tool calls/outputs in the Markdown transcript.",
    )
    add_log_level_arg(parser)
    args = parser.parse_args(argv)
    LOG.set_level(args.log_level)

    conv_names = fetch_conversation_names()

    if args.list:
        convs = list_conversations(args.brain_dir)
        if not convs:
            LOG.notice(f"找不到任何對話：{args.brain_dir}", msgid="LIST_EMPTY")
            return 0
        for conv_dir in convs:
            ts, preview = get_conversation_preview(conv_dir)
            name = conv_names.get(conv_dir.name, "(untitled)")
            print(f"{conv_dir.name}  {ts:<20}  {name:<22}  {preview}")
        return 0

    if args.no_tar and args.no_md:
        parser.error("Nothing to do when both --no-tar and --no-md are set.")

    targets: list[Path] = []
    if args.all:
        targets = list_conversations(args.brain_dir)
        if not targets:
            LOG.error(f"找不到任何對話：{args.brain_dir}", msgid="NO_CONV")
            return 1
    else:
        conv_id = args.conversation_id or os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
        if not conv_id:
            parser.error(
                "Provide a conversation_id, pass --all, or run with ANTIGRAVITY_CONVERSATION_ID set."
            )
        conv_dir = resolve_conversation_dir(args.brain_dir, conv_id)
        if conv_dir is None or not conv_dir.is_dir():
            LOG.error(f"找不到對話目錄：{args.brain_dir / conv_id}", msgid="DIR_MISSING", sd={"conv_id": conv_id})
            return 1
        targets = [conv_dir]

    LOG.info(f"開始備份 {len(targets)} 筆對話", msgid="START", sd={"count": len(targets), "dest": str(args.dest)})
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    total_files = 0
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
            LOG.info(f"已儲存：{path}（{size:,} bytes）", msgid="SAVED", sd={"bytes": size})
            total_files += 1

    LOG.notice(
        f"備份完成，共 {len(targets)} 筆對話（{total_files} 個檔案）",
        msgid="DONE",
        sd={"conversations": len(targets), "files": total_files},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
