"""Unit tests for backup_conversation.py."""

from __future__ import annotations

import io
import json
import os
import tarfile
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import backup_conversation as bc


def _create_fake_conversation(
    brain_dir: Path,
    conv_id: str,
    entries: list[dict],
    *,
    filename: str = "transcript_full.jsonl",
) -> Path:
    conv_dir = brain_dir / conv_id
    logs_dir = conv_dir / ".system_generated" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    transcript = logs_dir / filename
    with transcript.open("w", encoding="utf-8") as fh:
        for item in entries:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return conv_dir


class TestPathResolution(unittest.TestCase):
    def test_resolve_brain_dir_env_priority(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "ANTIGRAVITY_BRAIN_DIR": "/tmp/custom-brain",
                "ANTIGRAVITY_APP_DATA_DIR": "/tmp/app-data",
            },
            clear=False,
        ):
            self.assertEqual(bc.resolve_default_brain_dir(), Path("/tmp/custom-brain"))

    def test_resolve_brain_dir_from_app_data_dir(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"ANTIGRAVITY_BRAIN_DIR": "", "ANTIGRAVITY_APP_DATA_DIR": "/tmp/app-data"},
            clear=False,
        ):
            self.assertEqual(bc.resolve_default_brain_dir(), Path("/tmp/app-data/brain"))

    def test_resolve_brain_dir_from_home_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            ide_brain = fake_home / ".gemini" / "antigravity" / "brain"
            ide_brain.mkdir(parents=True)
            with mock.patch.dict(
                os.environ,
                {"ANTIGRAVITY_BRAIN_DIR": "", "ANTIGRAVITY_APP_DATA_DIR": ""},
                clear=False,
            ), mock.patch.object(Path, "home", return_value=fake_home):
                self.assertEqual(bc.resolve_default_brain_dir(), ide_brain)

    def test_resolve_dest_dir_override(self) -> None:
        with mock.patch.dict(os.environ, {"ANTIGRAVITY_BACKUP_DIR": "/tmp/my-backups"}, clear=False):
            self.assertEqual(bc.resolve_default_dest_dir(), Path("/tmp/my-backups"))

    def test_resolve_conversation_dir_blocks_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            brain = Path(tmp)
            valid = brain / "abc-123"
            valid.mkdir()
            self.assertEqual(bc.resolve_conversation_dir(brain, "abc-123"), valid.resolve())
            for bad in ("", ".", "..", "../etc", "a/b", "a\\b"):
                self.assertIsNone(bc.resolve_conversation_dir(brain, bad))


class TestFormattingAndSanitization(unittest.TestCase):
    def test_sanitize_name(self) -> None:
        self.assertEqual(bc.sanitize_name('  Hello: World/Test?  '), "Hello__World_Test")
        self.assertEqual(len(bc.sanitize_name("a" * 100, max_len=30)), 30)

    def test_extract_user_text(self) -> None:
        wrapped = "prefix\n<USER_REQUEST>\nLine 1\nLine 2\n</USER_REQUEST>\nsuffix"
        self.assertEqual(bc.extract_user_text(wrapped), "Line 1\nLine 2")
        self.assertEqual(bc.extract_user_text("  plain text  "), "plain text")

    def test_syslog_redacts_secrets(self) -> None:
        buf = io.StringIO()
        logger = bc.SyslogLogger("test_app", secrets=["super-secret-token"], stream=buf)
        logger.info(
            "token is super-secret-token",
            msgid="TEST",
            sd={"csrf": "super-secret-token", "ok": "visible"},
        )
        output = buf.getvalue()
        self.assertNotIn("super-secret-token", output)
        self.assertIn("<REDACTED>", output)
        self.assertIn('ok="visible"', output)


class TestBackupWorkflow(unittest.TestCase):
    def test_render_markdown_with_and_without_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            brain = Path(tmp)
            entries = [
                {
                    "type": "USER_INPUT",
                    "created_at": "2026-01-01T10:00:00Z",
                    "content": "<USER_REQUEST>\nHello agent\n</USER_REQUEST>",
                },
                {
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-01-01T10:00:05Z",
                    "content": "Hi there!",
                    "tool_calls": [
                        {"name": "run_command", "args": {"toolSummary": "Check status"}},
                    ],
                },
                {
                    "type": "GENERIC",
                    "exit_code": 0,
                    "content": "command output text",
                },
            ]
            conv_dir = _create_fake_conversation(brain, "conv-001", entries)
            transcript = bc.get_transcript_path(conv_dir)
            assert transcript is not None

            md_plain = bc.render_markdown("conv-001", transcript, include_tools=False, conv_name="Demo Chat")
            self.assertIn("# Demo Chat", md_plain)
            self.assertIn("Hello agent", md_plain)
            self.assertIn("Hi there!", md_plain)
            self.assertNotIn("Tool calls", md_plain)
            self.assertNotIn("command output text", md_plain)

            md_tools = bc.render_markdown("conv-001", transcript, include_tools=True, conv_name="Demo Chat")
            self.assertIn("Tool calls (1)", md_tools)
            self.assertIn("`run_command` — Check status", md_tools)
            self.assertIn("Tool output (exit 0)", md_tools)
            self.assertIn("command output text", md_tools)

    def test_cli_list_and_backup_all(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            dest = root / "dest"
            brain.mkdir()

            c1 = _create_fake_conversation(
                brain,
                "conv-alpha",
                [{"type": "USER_INPUT", "created_at": "2026-01-01T00:00:00Z", "content": "<USER_REQUEST>First</USER_REQUEST>"}],
            )
            time.sleep(0.02)
            _create_fake_conversation(
                brain,
                "conv-beta",
                [{"type": "USER_INPUT", "created_at": "2026-01-02T00:00:00Z", "content": "<USER_REQUEST>Second</USER_REQUEST>"}],
                filename="transcript.jsonl",
            )
            (brain / "tempmediaStorage").mkdir()
            (brain / ".hidden").mkdir()
            (brain / "not_a_dir.txt").write_text("x", encoding="utf-8")
            os.utime(c1, (time.time() - 60, time.time() - 60))

            with mock.patch.object(bc, "fetch_conversation_names", return_value={"conv-beta": "Beta Title"}):
                stdout_buf = io.StringIO()
                with redirect_stdout(stdout_buf):
                    rc = bc.main(["--list", "--brain-dir", str(brain), "--log-level", "error"])
                self.assertEqual(rc, 0)
                lines = [ln for ln in stdout_buf.getvalue().splitlines() if ln.strip()]
                self.assertEqual(len(lines), 2)
                self.assertTrue(lines[0].startswith("conv-beta"))
                self.assertIn("Beta Title", lines[0])
                self.assertTrue(lines[1].startswith("conv-alpha"))

                rc = bc.main(["--all", "--brain-dir", str(brain), "--dest", str(dest), "--log-level", "error"])
                self.assertEqual(rc, 0)

            alpha_dir = dest / "CONV-ALPHA"
            beta_dir = dest / "CONV-BETA_Beta_Title"
            self.assertTrue(alpha_dir.is_dir())
            self.assertTrue(beta_dir.is_dir())
            self.assertFalse((dest / "TEMPMEDIASTORAGE").exists())

            beta_tars = list(beta_dir.glob("*_full.tar.gz"))
            beta_mds = list(beta_dir.glob("*_transcript.md"))
            self.assertEqual(len(beta_tars), 1)
            self.assertEqual(len(beta_mds), 1)
            with tarfile.open(beta_tars[0], "r:gz") as tf:
                names = tf.getnames()
                self.assertTrue(any(n.endswith("transcript.jsonl") for n in names))

    def test_cli_rejects_traversal_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            dest = root / "dest"
            brain.mkdir()
            with mock.patch.object(bc, "fetch_conversation_names", return_value={}):
                rc = bc.main(["../etc", "--brain-dir", str(brain), "--dest", str(dest), "--log-level", "crit"])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
