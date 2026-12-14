from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from doc_review_queue.render import render_json, render_markdown, render_text


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "docs/en").mkdir(parents=True)
        (self.root / "docs/zh").mkdir(parents=True)
        (self.root / "doc-review.toml").write_text(
            'version = 1\nsource = "docs/en"\ntarget = "docs/zh"\n'
            'state = ".doc-review-state.json"\n',
            encoding="utf-8",
        )
        (self.root / "docs/en/guide.md").write_text("# Guide\nUse mode A.\n", encoding="utf-8")
        (self.root / "docs/zh/guide.md").write_text("# 指南\n使用模式 A。\n", encoding="utf-8")

    def command(self, *args: str, io_encoding: str = "utf-8") -> subprocess.CompletedProcess:
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(PROJECT_ROOT)
        environment["PYTHONUTF8"] = "1"
        environment["PYTHONIOENCODING"] = io_encoding
        return subprocess.run(
            [sys.executable, "-m", "doc_review_queue", *args],
            cwd=self.root,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
        )

    def test_report_only_then_check_then_acknowledgement(self) -> None:
        initial = self.command("status", "--format", "json")
        self.assertEqual(initial.returncode, 0, initial.stderr)
        self.assertEqual(json.loads(initial.stdout)["summary"]["needs_review"], 1)
        self.assertFalse((self.root / ".doc-review-state.json").exists())
        self.assertEqual(self.command("status", "--check").returncode, 1)
        acknowledged = self.command("ack", "guide.md")
        self.assertEqual(acknowledged.returncode, 0, acknowledged.stderr)
        self.assertEqual(self.command("status", "--check").returncode, 0)

    def test_pending_source_diff_survives_target_edit(self) -> None:
        acknowledged = self.command("ack", "guide.md")
        self.assertEqual(acknowledged.returncode, 0, acknowledged.stderr)
        (self.root / "docs/en/guide.md").write_text("# Guide\nUse mode B.\n", encoding="utf-8")
        (self.root / "docs/zh/guide.md").write_text("# 使用指南\n使用模式 A。\n", encoding="utf-8")
        result = self.command("status", "--format", "json", "--check")
        self.assertEqual(result.returncode, 1, result.stderr)
        entry = json.loads(result.stdout)["entries"][0]
        self.assertEqual(entry["status"], "source_changed")
        self.assertTrue(entry["target_edited"])
        self.assertIn("-Use mode A.", entry["diff"])
        self.assertIn("+Use mode B.", entry["diff"])
        without_diff = json.loads(self.command("status", "--format", "json", "--no-diff").stdout)
        self.assertEqual(without_diff["entries"][0]["diff"], "")

    def test_bad_configuration_is_exit_two_without_traceback(self) -> None:
        (self.root / "doc-review.toml").write_text("source = [", encoding="utf-8")
        result = self.command("status", "--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_acknowledgement_requires_named_documents(self) -> None:
        result = self.command("ack")
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / ".doc-review-state.json").exists())

    def test_diff_options_are_mutually_exclusive(self) -> None:
        result = self.command("status", "--diff", "--no-diff")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)

    def test_first_run_explains_missing_config_and_bad_keys(self) -> None:
        config = self.root / "doc-review.toml"
        config.unlink()
        missing = self.command("status")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("--config PATH", missing.stderr)
        self.assertIn("doc-review.toml", missing.stderr)
        config.write_text('version = 1\nsource = "docs/en"\n', encoding="utf-8")
        incomplete = self.command("status")
        self.assertEqual(incomplete.returncode, 2)
        self.assertIn("'target'", incomplete.stderr)
        self.assertEqual(incomplete.stdout, "")

    def test_ack_names_the_missing_side_and_explains_relative_paths(self) -> None:
        source = self.command("ack", "docs/en/guide.md")
        self.assertEqual(source.returncode, 2)
        self.assertIn("relative to 'docs/en'", source.stderr)
        (self.root / "docs/zh/guide.md").unlink()
        target = self.command("ack", "guide.md")
        self.assertEqual(target.returncode, 2)
        self.assertIn("Missing translation: docs/zh/guide.md", target.stderr)
        self.assertFalse((self.root / ".doc-review-state.json").exists())

    def test_utf8_output_after_ack_even_with_legacy_pipe_encoding(self) -> None:
        name = "入门/☀.mdx"
        for directory in ["docs/en", "docs/zh"]:
            doc = self.root / directory / name
            doc.parent.mkdir()
            doc.write_text("☀\n", encoding="utf-8")
        ack = self.command("ack", name, io_encoding="ascii")
        self.assertEqual(ack.returncode, 0, ack.stderr)
        self.assertIn(name, ack.stdout)
        self.assertIn(".doc-review-state.json", ack.stdout)
        status = self.command("status", io_encoding="ascii")
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn(f"[MATCH] {name}", status.stdout)
        self.assertNotIn("[OK]", status.stdout)

    def test_corrupt_or_unparsable_state_is_exit_two_and_preserved(self) -> None:
        state = self.root / ".doc-review-state.json"
        for raw in [b'{"x":' + b'1'*5000 + b'}', b'['*2000 + b']'*2000, b'<<<<<<< HEAD\n']:
            with self.subTest(length=len(raw)):
                state.write_bytes(raw)
                result = self.command("ack", "guide.md")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn("restore", result.stderr)
                self.assertIn(state.name, result.stderr)
                self.assertEqual(state.read_bytes(), raw)

    def test_explicit_config_from_elsewhere_and_leading_dash_name(self) -> None:
        config = self.root / "doc-review.toml"
        project = self.root / "my project"
        project.mkdir()
        config.rename(project / config.name)
        (self.root / "docs").rename(project / "docs")
        for tree in ["en", "zh"]:
            (project / "docs" / tree / "-guide.md").write_bytes(b"Text\n")
        result = self.command("ack", "--config", "my project/doc-review.toml", "--", "-guide.md")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / ".doc-review-state.json").exists())
        state = json.loads((project / ".doc-review-state.json").read_bytes())
        self.assertEqual(list(state["entries"]), ["-guide.md"])

    def test_first_queue_explains_ack_without_claiming_a_translation_edit(self) -> None:
        queue = self.command("status")
        self.assertIn("'ack'", queue.stdout)
        self.assertIn("exact path", queue.stdout)
        table = self.command("status", "--format", "markdown")
        self.assertIn("No review baseline | N/A", table.stdout)
        self.assertFalse((self.root / ".doc-review-state.json").exists())

    def test_bundled_demo_report_and_exit_code(self) -> None:
        demo = PROJECT_ROOT / "examples/demo"
        args = ("status", "--config", str(demo / "doc-review.toml"))
        state = demo / ".doc-review-state.json"
        before = state.read_bytes()
        check = self.command(*args, "--format", "json", "--check")
        self.assertEqual(check.returncode, 1, check.stderr)
        data = json.loads(check.stdout)
        self.assertEqual(data["summary"]["files"], 5)
        self.assertEqual(data["summary"]["needs_review"], 4)
        self.assertEqual([e["status"] for e in data["entries"]], [
            "missing_translation", "unreviewed", "source_unchanged", "source_changed", "orphaned",
        ])
        changed = data["entries"][3]
        self.assertTrue(changed["target_edited"])
        self.assertIn("--mode legacy", changed["diff"])
        self.assertIn("--mode current", changed["diff"])
        rendered = self.command(*args, "--format", "markdown")
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        self.assertEqual(rendered.stdout, (demo / "report.md").read_text(encoding="utf-8"))
        self.assertEqual(state.read_bytes(), before)


class ReportTests(unittest.TestCase):
    def report(self) -> dict:
        return {
            "schema_version": 1,
            "source": "docs/en",
            "target": "docs/zh",
            "summary": {"files": 1, "needs_review": 1},
            "entries": [
                {
                    "path": "guide|<tag>.md",
                    "status": "source_changed",
                    "needs_review": True,
                    "target_edited": True,
                    "source_sha256": "a" * 64,
                    "reviewed_source_sha256": "b" * 64,
                    "diff": "--- old\n+++ new\n-```sh\n+````sh\n+echo \x1b[31mhello\n",
                }
            ],
        }

    def test_markdown_preserves_source_as_a_literal_diff(self) -> None:
        output = render_markdown(self.report())
        self.assertIn("`````diff", output)
        self.assertIn("guide\\|&lt;tag&gt;\\.md", output)
        self.assertNotIn("\x1b", output)
        self.assertIn("does not verify translation quality", output)

    def test_text_escapes_terminal_control_sequences(self) -> None:
        output = render_text(self.report(), include_diff=True)
        self.assertNotIn("\x1b", output)
        self.assertIn("\\u001b[31m", output)

    def test_source_diff_keeps_trailing_whitespace(self) -> None:
        report = self.report()
        report["entries"][0]["diff"] = "--- old\n+++ new\n-before\n+after   \n"
        self.assertIn("+after   \n", render_markdown(report))
        self.assertIn("+after   \n", render_text(report, include_diff=True))

    def test_json_escapes_control_characters_without_losing_data(self) -> None:
        report = self.report()
        report["entries"][0]["diff"] = "+\u009b31m示例\u202e\n"
        encoded = render_json(report)
        self.assertNotIn("\u009b", encoded)
        self.assertNotIn("\u202e", encoded)
        self.assertEqual(json.loads(encoded), report)


if __name__ == "__main__":
    unittest.main()
