"""Run the opt-in workflow in fresh processes with synthetic notes and events."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "demo" / "STATE.json"
NOTE = {"text": "Review case handling", "source": "Demo review"}


class AutoTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "örnek proje"
        self.root.mkdir()
        self.home = self.root / ".handoff"
        self.draft = self.home / "STATE.json"
        self.agents = self.root / "AGENTS.md"
        self.cli("init", "--name", "Demo")
        shutil.copyfile(SAMPLE, self.draft)
        self.cli("checkpoint")
        self.initial = self.load()

    def cli(self, *args, data="", expected=0, root=None):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "handoff_kit", "--root", str(root or self.root), *args],
            input=data, capture_output=True, cwd=ROOT, encoding="utf-8", timeout=30,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        if expected:
            self.assertEqual(result.stdout, "")
            return result.stderr
        return result.stdout

    def load(self):
        return json.loads(self.draft.read_bytes())

    def status(self):
        return json.loads(self.cli("auto", "status"))

    def record(self, delta, *options, digest=None, expected=0):
        sha = digest or self.status()["draft_digest"]
        return self.cli("auto", "record", "--if-draft", sha, *options,
                        data=json.dumps(delta), expected=expected)

    def hook(self, event="Stop"):
        marker = "synthetic-message-must-not-be-saved"
        payload = {
            "hook_event_name": event, "last_assistant_message": marker,
            "session_id": marker, "transcript_path": marker, "cwd": marker,
        }
        output = self.cli("auto", "hook", data=json.dumps(payload))
        self.assertIsInstance(json.loads(output), dict)
        self.assertNotIn(marker, output)
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(marker.encode(), path.read_bytes())

    def test_disabled_by_default(self):
        state = self.status()
        self.assertFalse(state["enabled"])
        self.assertEqual(state["draft"], "clean")
        self.assertEqual(state["latest"], json.loads(self.cli("log"))[-1])
        self.record({"status": NOTE}, expected=1)
        self.hook()
        self.assertEqual(self.load(), self.initial)
        self.assertFalse(self.agents.exists())

    def test_initial_record_is_validated_before_first_write(self):
        other = self.root.parent / "new"
        other.mkdir()
        self.cli("init", "--name", "Booklist", root=other)
        self.cli("auto", "enable", root=other)
        draft = other / ".handoff" / "STATE.json"
        before = draft.read_bytes()
        status = json.loads(self.cli("auto", "status", root=other))
        self.assertEqual(status["draft"], "initial")
        self.assertIsNone(status["latest"])
        args = ("auto", "record", "--if-draft", status["draft_digest"])
        fields = {k: self.initial[k] for k in ("project", "requirements", "next", "status")}
        fields["project"].pop("name")
        for bad in ({"status": NOTE}, dict(fields, status=dict(NOTE, text="demo@example.invalid"))):
            self.cli(*args, data=json.dumps(bad), expected=1, root=other)
            self.assertEqual(draft.read_bytes(), before)
        self.cli(*args, data=json.dumps(fields), root=other)
        state = json.loads(draft.read_bytes())
        self.assertEqual(state["project"]["name"], "Booklist")
        self.assertEqual(state["tasks"], [])
        self.assertEqual(state["base_revision"], 1)
        self.cli("validate", root=other)

    def test_hook_config_is_print_only_and_local_to_the_selected_directory(self):
        config = json.loads(self.cli("auto", "hooks"))
        self.assertEqual(set(config["hooks"]), {"PreCompact", "Stop"})
        for entries in config["hooks"].values():
            self.assertEqual(entries[0]["hooks"][0]["command"], "context-handoff auto hook")
        self.assertFalse((self.root / ".codex").exists())
        self.cli("auto", "enable")
        self.record({"next": [NOTE]}, "--defer")
        subdir = self.root / "nested"
        subdir.mkdir()
        self.cli("auto", "hook", data=json.dumps({"cwd": str(self.root)}), root=subdir)
        self.assertEqual(list(subdir.iterdir()), [])
        self.assertEqual(self.status()["draft"], "pending")
        self.cli("auto", "hook", data="irrelevant event with no JSON")
        self.assertEqual(self.status()["latest"]["revision"], 2)

    def test_no_implicit_setup_in_bundle_only_directory(self):
        incoming = self.root.parent / "incoming"
        (incoming / ".handoff").mkdir(parents=True)
        self.cli("auto", "enable", "--agents", expected=1, root=incoming)
        self.assertEqual(list((incoming / ".handoff").iterdir()), [])
        self.assertFalse((incoming / "AGENTS.md").exists())

    def test_manual_changes_block_record_even_with_current_digest(self):
        self.cli("auto", "enable")
        manual = dict(self.initial, status=NOTE)
        self.draft.write_text(json.dumps(manual), encoding="utf-8")
        self.assertEqual(self.status()["draft"], "unsaved")
        self.record({"next": [NOTE]}, expected=1)
        self.assertEqual(self.load(), manual)
        self.draft.write_bytes(b"{")
        self.assertEqual(self.status()["draft"], "invalid")
        self.assertIsNone(self.status()["draft_digest"])
        self.assertEqual(self.status()["latest"]["revision"], 1)

    def test_chained_updates_and_writer_lock(self):
        self.cli("auto", "enable")
        self.record({"status": NOTE}, "--defer")
        digest = self.status()["draft_digest"]
        self.record({"next": [NOTE]}, "--defer")
        self.record({"unknowns": [NOTE]}, digest=digest, expected=1)
        lock = self.home / ".lock"
        lock.write_bytes(b"")
        self.hook()
        self.assertTrue(lock.is_file())
        self.assertEqual(self.status()["draft"], "pending")
        lock.unlink()
        self.hook()
        self.assertEqual(self.load()["status"], NOTE)
        self.assertEqual(self.load()["next"], [NOTE])
        self.assertEqual(self.status()["latest"]["revision"], 2)

    def test_malformed_and_oversized_updates_never_modify_draft(self):
        self.cli("auto", "enable")
        before = self.draft.read_bytes()
        opts = ("auto", "record", "--if-draft", self.status()["draft_digest"])
        for data in ('{"next":[],"next":[]}', '[]', 'null', '{}', 'x' * 65537):
            self.cli(*opts, data=data, expected=1)
        duplicate = self.initial["tasks"][0]
        self.record({"tasks": [duplicate, duplicate]}, expected=1)
        self.assertEqual(self.draft.read_bytes(), before)

    def test_links_are_never_followed_for_setup_or_hook(self):
        target = self.root / "user-file"
        target.write_bytes(b"preserve")
        try:
            self.agents.symlink_to(target)
        except OSError:
            self.skipTest("No symlink permission")
        self.cli("auto", "enable", "--agents")
        self.cli("auto", "disable")
        self.assertTrue(self.agents.is_symlink())
        (self.home / "AUTO.json").symlink_to(target)
        self.hook()
        self.cli("auto", "enable", expected=1)
        self.assertEqual(target.read_bytes(), b"preserve")

    def test_agents_install_is_repeatable_and_removable(self):
        for _ in range(2):
            self.cli("auto", "enable", "--agents", "--lang", "tr")
            self.assertIn("auto record", self.agents.read_text(encoding="utf-8"))
        self.assertTrue(self.status()["enabled"])
        for _ in range(2):
            self.cli("auto", "disable")
            self.assertFalse(self.agents.exists())
        self.assertFalse(self.status()["enabled"])
        self.assertEqual(self.status()["latest"]["revision"], 1)

    def test_preserves_existing_and_user_edited_instructions(self):
        original = b"Existing project instructions\n"
        self.agents.write_bytes(original)
        self.cli("auto", "enable", "--agents")
        self.assertEqual(self.agents.read_bytes(), original)
        self.cli("auto", "disable")
        self.assertEqual(self.agents.read_bytes(), original)
        self.agents.unlink()
        self.cli("auto", "enable", "--agents")
        edited = self.agents.read_bytes() + original
        self.agents.write_bytes(edited)
        self.cli("auto", "disable")
        self.assertEqual(self.agents.read_bytes(), edited)

    def test_merge_preserves_history_and_repeating_delta_is_a_noop(self):
        self.cli("auto", "enable")
        task = dict(self.initial["tasks"][0], status="done")
        delta = {
            "project": {"code_ref": "queue-v2"}, "status": NOTE,
            "tasks": [task], "next": [NOTE], "requirements": [NOTE],
            "decisions": [dict(NOTE, reason="Avoid ambiguity")],
            "changes": [dict(NOTE, paths=["main.py"])], "unknowns": [NOTE],
            "verification": [dict(self.initial["verification"][0], code_ref="queue-v2",
                                  outcome="unverified", evidence="Check pending")],
        }
        self.record(delta)
        self.record(delta)
        actual = self.load()
        self.assertEqual(actual["project"], dict(self.initial["project"], code_ref="queue-v2"))
        self.assertEqual(actual["status"], NOTE)
        self.assertEqual(actual["next"], [NOTE])
        self.assertEqual(actual["tasks"], [task, self.initial["tasks"][1]])
        for field in ("requirements", "decisions", "changes", "verification", "unknowns"):
            self.assertEqual(actual[field], self.initial[field] + delta[field])
        self.assertEqual(self.status()["latest"]["revision"], 2)
        self.assertFalse(list(self.home.glob("*.zip")))
        self.cli("validate")

    def test_stale_input_cannot_overwrite_newer_work(self):
        self.cli("auto", "enable")
        sha = self.status()["draft_digest"]
        self.record({"status": NOTE}, digest=sha)
        saved = self.draft.read_bytes()
        self.record({"next": [NOTE]}, digest=sha, expected=1)
        self.assertEqual(self.draft.read_bytes(), saved)
        self.assertEqual(self.status()["latest"]["revision"], 2)

    def test_rejected_data_never_reaches_draft_or_checkpoint(self):
        self.cli("auto", "enable")
        before = self.draft.read_bytes()
        sha = self.status()["draft_digest"]
        marker = "X" * 32
        for delta in (
            {"base_revision": 1}, {"schema_version": 1}, {"base_digest": "a" * 64},
            {"next": []}, {"transcript": marker},
            {"status": dict(NOTE, text="https://files.example.invalid/?sig=" + marker)},
            {"status": dict(NOTE, text="?sig=short")},
            {"status": dict(NOTE, text="https://files.example.invalid/demo")},
            {"decisions": [dict(NOTE, reason="sk-" + marker)]},
        ):
            error = self.record(delta, "--defer", digest=sha, expected=1)
            self.assertNotIn(marker, error)
            self.assertEqual(self.draft.read_bytes(), before)
        self.hook()
        self.assertEqual(self.status()["latest"]["revision"], 1)

    def test_hooks_only_save_deferred_content_once(self):
        self.cli("auto", "enable")
        self.record({"status": NOTE}, "--defer")
        state = self.status()
        self.assertEqual(state["draft"], "pending")
        self.assertEqual(state["latest"]["revision"], 1)
        self.hook("PreCompact")
        self.assertEqual(self.status()["draft"], "clean")
        self.hook()
        self.assertEqual(self.status()["latest"]["revision"], 2)
        self.assertEqual(self.load()["status"], NOTE)
        self.assertFalse(list(self.home.glob("*.zip")))

    def test_hook_preserves_manual_edits_after_deferral(self):
        self.cli("auto", "enable")
        self.record({"status": NOTE}, "--defer")
        changed = dict(self.load(), next=[NOTE])
        self.draft.write_text(json.dumps(changed), encoding="utf-8")
        self.hook()
        self.assertEqual(self.load(), changed)
        self.assertEqual(len(json.loads(self.cli("log"))), 1)

    def test_disable_prevents_pending_autosave(self):
        self.cli("auto", "enable")
        self.record({"status": NOTE}, "--defer")
        pending = self.draft.read_bytes()
        self.cli("auto", "disable")
        self.hook()
        self.assertEqual(self.draft.read_bytes(), pending)
        self.assertEqual(self.status()["latest"]["revision"], 1)

    def test_flushed_checkpoint_resumes_in_a_fresh_directory(self):
        self.cli("auto", "enable")
        self.record({"next": [NOTE]}, "--defer")
        self.cli("auto", "flush")
        saved = self.status()["latest"]
        self.assertEqual(saved["revision"], 2)
        self.cli("export")
        receiver = self.root.parent / "receiver"
        (receiver / ".handoff").mkdir(parents=True)
        name = "handoff-r000002.zip"
        shutil.copyfile(self.home / name, receiver / ".handoff" / name)
        options = ("--bundle", name, "--digest", saved["digest"])
        self.cli("validate", *options, root=receiver)
        text = self.cli("resume", "--lang", "tr", *options, root=receiver)
        self.assertEqual(text, self.cli("resume", "--lang", "tr"))
        self.assertIn(NOTE["text"], text)
        self.assertIn(self.initial["decisions"][0]["text"], text)
