"""Behavior and filesystem boundary tests for explicit review snapshots."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from doc_review_queue.core import QueueError, acknowledge, collect, load_config


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.config_path = self.root / "doc-review.toml"
        self.config_path.write_text(
            'version = 1\nsource = "docs/en"\ntarget = "docs/zh"\n', encoding="utf-8"
        )
        self.source = self.root / "docs/en"
        self.target = self.root / "docs/zh"
        self.source.mkdir(parents=True)
        self.target.mkdir(parents=True)
        self.config = load_config(self.config_path)

    def write(self, tree, name, text):
        path = tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def pair(self, name="guide.md", source="# Hello\n", target="# 你好\n"):
        self.write(self.source, name, source)
        self.write(self.target, name, target)

    def entry(self, name="guide.md"):
        return next(item for item in collect(self.config)["entries"] if item["path"] == name)

    def test_source_change_requires_explicit_ack_even_after_translation_edit(self):
        self.pair()
        self.assertEqual(self.entry()["status"], "unreviewed")
        self.assertTrue(self.entry()["needs_review"])
        self.assertFalse(self.config.state.exists())
        self.assertEqual(acknowledge(self.config, ["guide.md"]), ["guide.md"])
        self.assertEqual(self.entry()["status"], "source_unchanged")
        self.write(self.source, "guide.md", "# Updated source\n")
        self.write(self.target, "guide.md", "# 你好！\n")
        item = self.entry()
        self.assertEqual(item["status"], "source_changed")
        self.assertTrue(item["needs_review"])
        self.assertTrue(item["target_edited"])
        self.assertIn("-# Hello\n", item["diff"])
        self.assertIn("+# Updated source\n", item["diff"])
        acknowledge(self.config, ["guide.md"])
        self.assertEqual(self.entry()["status"], "source_unchanged")
        self.assertFalse(self.entry()["target_edited"])

    def test_target_only_change_does_not_claim_a_source_change(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        before = self.config.state.read_bytes()
        self.write(self.target, "guide.md", "# 更自然的译文\n")
        item = self.entry()
        self.assertEqual(item["status"], "source_unchanged")
        self.assertFalse(item["needs_review"])
        self.assertTrue(item["target_edited"])
        self.assertEqual(item["diff"], "")
        self.assertEqual(self.config.state.read_bytes(), before)

    def test_missing_orphaned_and_deleted_pairs(self):
        self.pair("deleted.md")
        acknowledge(self.config, ["deleted.md"])
        (self.source / "deleted.md").unlink()
        (self.target / "deleted.md").unlink()
        self.write(self.source, "missing.md", "Translate me\n")
        self.write(self.target, "orphan.mdx", "No source\n")
        queue = collect(self.config)
        self.assertEqual(
            [(item["path"], item["status"]) for item in queue["entries"]],
            [("missing.md", "missing_translation"), ("orphan.mdx", "orphaned")],
        )
        self.assertEqual(queue["summary"]["files"], 2)
        self.assertEqual(queue["summary"]["needs_review"], 2)
        self.assertIsNone(queue["entries"][1]["source_sha256"])

    def test_ack_failure_does_not_create_a_partial_state(self):
        self.pair("a.md")
        self.write(self.source, "z.md", "Missing target\n")
        with self.assertRaises(QueueError):
            acknowledge(self.config, ["a.md", "z.md"])
        self.assertFalse(self.config.state.exists())

    def test_ack_failure_preserves_existing_state(self):
        self.pair("a.md")
        acknowledge(self.config, ["a.md"])
        before = self.config.state.read_bytes()
        self.write(self.source, "a.md", "Changed\n")
        self.write(self.source, "z.md", "Missing target\n")
        with self.assertRaises(QueueError):
            acknowledge(self.config, ["a.md", "z.md"])
        self.assertEqual(self.config.state.read_bytes(), before)
        self.assertEqual(self.entry("a.md")["status"], "source_changed")

    def test_paths_must_be_explicit_safe_and_canonical(self):
        self.pair()
        invalid = [
            "../guide.md", "/tmp/guide.md", "sub/../guide.md", "./guide.md",
            "sub//guide.md", "C:/guide.md", "C:\\guide.md", "sub\\guide.md",
            "", "guide.txt", "guide.md\x00",
        ]
        for path in invalid:
            with self.subTest(path=path), self.assertRaises(QueueError):
                acknowledge(self.config, [path])
        with self.assertRaises(QueueError):
            acknowledge(self.config, [])
        self.assertFalse(self.config.state.exists())

    def test_duplicate_paths_are_acknowledged_once_in_sorted_order(self):
        self.pair("z.md")
        self.pair("a.md")
        self.assertEqual(acknowledge(self.config, ["z.md", "a.md", "z.md"]), ["a.md", "z.md"])

    def test_corrupted_state_is_rejected_without_overwriting_it(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        good = json.loads(self.config.state.read_text(encoding="utf-8"))
        versions = []
        for field, value in (("version", 2), ("version", True), ("source", "elsewhere"), ("entries", [])):
            bad = copy.deepcopy(good)
            bad[field] = value
            versions.append(json.dumps(bad))
        for field, value in (
            ("source_sha256", "0" * 64),
            ("target_sha256", "not-a-hash"),
            ("source_text", "Altered snapshot\n"),
            ("source_text", "# Hello\r\n"),
        ):
            bad = copy.deepcopy(good)
            bad["entries"]["guide.md"][field] = value
            versions.append(json.dumps(bad))
        bad = copy.deepcopy(good)
        bad["entries"]["../guide.md"] = bad["entries"].pop("guide.md")
        versions.extend([json.dumps(bad), "{", '"not an object"', '{"version":1,"version":1}'])
        for encoded in versions:
            with self.subTest(state=encoded):
                self.config.state.write_text(encoded, encoding="utf-8")
                before = self.config.state.read_bytes()
                with self.assertRaises(QueueError):
                    collect(self.config)
                with self.assertRaises(QueueError):
                    acknowledge(self.config, ["guide.md"])
                self.assertEqual(self.config.state.read_bytes(), before)

    def test_crlf_and_utf8_bom_are_normalized(self):
        name = "入门/安装.mdx"
        self.pair(name, "\ufeff# Hello\r\n\r\nWorld\r\n", "\ufeff# 你好\r\n")
        acknowledge(self.config, [name])
        self.write(self.source, name, "# Hello\n\nWorld\n")
        self.write(self.target, name, "# 你好\n")
        item = self.entry(name)
        self.assertEqual(item["status"], "source_unchanged")
        self.assertFalse(item["target_edited"])
        state = json.loads(self.config.state.read_text(encoding="utf-8"))
        self.assertEqual(state["entries"][name]["source_text"], "# Hello\n\nWorld\n")

    def test_final_newline_change_has_a_readable_diff(self):
        self.pair(source="Hello")
        acknowledge(self.config, ["guide.md"])
        self.write(self.source, "guide.md", "Hello\n")
        item = self.entry()
        self.assertEqual(item["status"], "source_changed")
        self.assertIn("\\ No newline at end of file", item["diff"])

    def symlink(self, target, link, *, directory=False):
        try:
            os.symlink(target, link, target_is_directory=directory)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Symbolic links unavailable: {error}")

    def test_document_symlinks_are_rejected(self):
        real = self.write(self.root, "outside.md", "Outside\n")
        self.symlink(real, self.source / "guide.md")
        self.write(self.target, "guide.md", "Target\n")
        with self.assertRaises(QueueError):
            collect(self.config)
        with self.assertRaises(QueueError):
            acknowledge(self.config, ["guide.md"])
        self.assertFalse(self.config.state.exists())

    def test_directory_symlinks_are_not_followed(self):
        outside = self.root / "outside"
        outside.mkdir()
        self.write(outside, "guide.md", "Outside\n")
        self.symlink(outside, self.source / "linked", directory=True)
        with self.assertRaises(QueueError):
            collect(self.config)

    if os.name == "nt":
        def test_windows_directory_junctions_are_not_followed(self):
            import _winapi

            other = self.root / "other"
            self.write(other, "guide.md", "Outside the source tree\n")
            link = self.source / "linked"
            try:
                _winapi.CreateJunction(str(other), str(link))
            except PermissionError as error:
                self.skipTest(f"Directory junction creation unavailable: {error}")
            self.addCleanup(link.rmdir)
            self.write(self.target, "linked/guide.md", "Target\n")
            with self.assertRaisesRegex(QueueError, "junction"):
                collect(self.config)
            with self.assertRaisesRegex(QueueError, "junction"):
                acknowledge(self.config, ["linked/guide.md"])
            self.assertFalse(self.config.state.exists())

    def test_target_and_state_symlinks_are_rejected(self):
        self.pair()
        (self.target / "guide.md").unlink()
        outside = self.write(self.root, "outside.md", "Outside\n")
        self.symlink(outside, self.target / "guide.md")
        with self.assertRaises(QueueError):
            acknowledge(self.config, ["guide.md"])
        (self.target / "guide.md").unlink()
        self.write(self.target, "guide.md", "Target\n")
        unrelated = self.root / "unrelated.json"
        unrelated.write_text('{"keep": true}', encoding="utf-8")
        self.symlink(unrelated, self.config.state)
        with self.assertRaises(QueueError):
            acknowledge(self.config, ["guide.md"])
        self.assertEqual(unrelated.read_text(encoding="utf-8"), '{"keep": true}')

    def test_configuration_disallows_escape_overlap_and_overwriting_config(self):
        invalid = [
            ('../outside', 'docs/zh', '.state.json'),
            ('docs/en', 'docs/en', '.state.json'),
            ('docs', 'docs/zh', '.state.json'),
            ('docs/en', 'docs/zh', 'docs/en/state.json'),
            ('docs/en', 'docs/zh', 'doc-review.toml'),
        ]
        for source, target, state in invalid:
            with self.subTest(source=source, target=target, state=state):
                self.config_path.write_text(
                    f'version = 1\nsource = "{source}"\ntarget = "{target}"\nstate = "{state}"\n',
                    encoding="utf-8",
                )
                with self.assertRaises(QueueError):
                    load_config(self.config_path)

    def test_exclusions_apply_to_both_trees_and_acknowledgement(self):
        self.pair("drafts/work.md")
        self.pair("guide.md")
        self.write(self.source, "image.txt", "Not Markdown\n")
        self.write(self.source, "UPPER.MD", "Case-sensitive suffix\n")
        with self.config_path.open("a", encoding="utf-8") as handle:
            handle.write('exclude = ["drafts/*"]\n')
        self.config = load_config(self.config_path)
        self.assertEqual([entry["path"] for entry in collect(self.config)["entries"]], ["guide.md"])
        with self.assertRaises(QueueError):
            acknowledge(self.config, ["drafts/work.md"])

    def test_missing_target_directory_is_a_queue_but_missing_source_is_an_error(self):
        self.write(self.source, "guide.md", "Source\n")
        self.target.rmdir()
        self.assertEqual(self.entry()["status"], "missing_translation")
        (self.source / "guide.md").unlink()
        self.source.rmdir()
        with self.assertRaises(QueueError):
            collect(self.config)

    def test_invalid_utf8_is_an_error_not_a_partial_scan(self):
        self.pair()
        (self.source / "broken.md").write_bytes(b"\xff\xfe")
        with self.assertRaises(QueueError):
            collect(self.config)

    def test_config_bom_and_nested_state_only_created_on_ack(self):
        self.pair("setup/guide.mdx")
        self.config_path.write_text(
            'version = 1\nsource = "docs/en"\ntarget = "docs/zh"\nstate = "state/zh.json"\n',
            encoding="utf-8-sig",
        )
        config = load_config(self.config_path)
        self.assertEqual(collect(config)["summary"]["unreviewed"], 1)
        self.assertFalse(config.state.parent.exists())
        acknowledge(config, ["setup/guide.mdx"])
        self.assertTrue(config.state.is_file())
        self.assertEqual(collect(config)["summary"]["needs_review"], 0)
        self.assertFalse(self.config.state.exists())

    def test_ack_requires_exact_case_in_both_trees_and_all_components(self):
        self.pair("setup/guide.md")
        for wrong in ["Setup/guide.md", "setup/GUIDE.md"]:
            with self.subTest(path=wrong), self.assertRaisesRegex(QueueError, "Missing source"):
                acknowledge(self.config, [wrong])
        self.write(self.source, "notes.md", "Note\n")
        self.write(self.target, "Notes.md", "笔记\n")
        with self.assertRaisesRegex(QueueError, "Missing translation"):
            acknowledge(self.config, ["notes.md"])
        self.assertFalse(self.config.state.exists())

    def test_selected_ack_keeps_other_entries_and_documents_untouched(self):
        self.pair("a.md")
        self.pair("b.md")
        acknowledge(self.config, ["a.md", "b.md"])
        before = json.loads(self.config.state.read_bytes())["entries"]
        self.write(self.source, "a.md", "A changed\n")
        self.write(self.source, "b.md", "B changed\n")
        self.write(self.target, "b.md", "B 译文\n")
        acknowledge(self.config, ["b.md"])
        after = json.loads(self.config.state.read_bytes())["entries"]
        self.assertEqual(before["a.md"], after["a.md"])
        self.assertNotEqual(before["b.md"], after["b.md"])
        self.assertEqual(self.entry("a.md")["status"], "source_changed")
        self.assertEqual((self.source / "b.md").read_bytes(), b"B changed\n")
        self.assertEqual((self.target / "b.md").read_bytes(), "B 译文\n".encode())

    def test_deleted_pair_is_hidden_but_checkpoint_is_retained(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        before = self.config.state.read_bytes()
        (self.target / "guide.md").unlink()
        self.assertTrue(self.entry()["target_edited"])
        (self.source / "guide.md").unlink()
        self.assertEqual(collect(self.config)["entries"], [])
        self.assertEqual(self.config.state.read_bytes(), before)
        self.pair(source="Different content\n")
        self.assertEqual(self.entry()["status"], "source_changed")

    def test_invalid_state_does_not_look_like_an_absent_file(self):
        self.pair()
        self.config.state.mkdir()
        with self.assertRaisesRegex(QueueError, "regular file"):
            collect(self.config)
        with self.assertRaisesRegex(QueueError, "regular file"):
            acknowledge(self.config, ["guide.md"])
        self.assertTrue(self.config.state.is_dir())

    def test_ambiguous_normalization_cannot_create_an_unreadable_checkpoint(self):
        for source in ["\ufeff\ufeffHello\n", "Hello\r\r\n"]:
            self.pair(source=source)
            with self.subTest(source=source), self.assertRaisesRegex(QueueError, "repeated"):
                acknowledge(self.config, ["guide.md"])
            self.assertFalse(self.config.state.exists())

    def test_state_changed_while_serializing_is_preserved(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        concurrent = self.config.state.read_bytes() + b"\n"
        self.write(self.source, "guide.md", "changed\n")
        with patch("doc_review_queue.core.os.fsync",
                   side_effect=lambda fd: self.config.state.write_bytes(concurrent)):
            with self.assertRaisesRegex(QueueError, "state file changed"):
                acknowledge(self.config, ["guide.md"])
        self.assertEqual(self.config.state.read_bytes(), concurrent)
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_failed_replace_keeps_checkpoint_and_removes_temporary_file(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        original = self.config.state.read_bytes()
        self.write(self.source, "guide.md", "changed\n")
        with patch("doc_review_queue.core.os.replace", side_effect=PermissionError("busy")):
            with self.assertRaisesRegex(QueueError, "Cannot save state"):
                acknowledge(self.config, ["guide.md"])
        self.assertEqual(original, self.config.state.read_bytes())
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_omitting_diff_does_not_compute_or_hide_pending_work(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        self.write(self.source, "guide.md", "changed\n")
        with patch("doc_review_queue.core._diff", side_effect=AssertionError):
            report = collect(self.config, include_diff=False)
        self.assertEqual(report["entries"][0]["diff"], "")
        self.assertEqual(report["summary"]["source_changed"], 1)
        self.assertEqual(report["summary"]["needs_review"], 1)

    def test_state_cannot_be_a_parent_of_an_absent_tree(self):
        self.config_path.write_text(
            'version = 1\nsource = "docs/en"\ntarget = "other/zh"\nstate = "other"\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(QueueError, "separate"):
            load_config(self.config_path)

    def test_unreadable_state_is_never_treated_as_a_fresh_start(self):
        self.pair()
        acknowledge(self.config, ["guide.md"])
        old = self.config.state.read_bytes()
        original = Path.lstat

        def restricted(path):
            if path == self.config.state:
                raise PermissionError("state is unreadable")
            return original(path)

        with patch.object(Path, "lstat", restricted):
            with self.assertRaisesRegex(QueueError, "unreadable"):
                collect(self.config)
            with self.assertRaisesRegex(QueueError, "unreadable"):
                acknowledge(self.config, ["guide.md"])
        self.assertEqual(old, self.config.state.read_bytes())


if __name__ == "__main__":
    unittest.main()
