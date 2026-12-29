"""Project-scoped Codex integration tested through subprocesses and hook entry points."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from handoff_kit.codex import Checkpoints
from handoff_kit.codex_mcp import Session, serve
from handoff_kit.model import Problem, decode, encode
from handoff_kit.storage import Store

ROOT = Path(__file__).resolve().parents[1]
DEMO = decode((ROOT / "examples/demo/STATE.json").read_bytes())
FIRST = {k: v for k, v in DEMO.items() if k not in ("base_revision", "base_digest", "schema_version", "changes")}
NOTE = {"text": "Preserve order", "source": "Synthetic review"}
DELTA = {"decisions": [dict(NOTE, reason="Make output predictable")]}
SECRET = "sk-" + "X" * 24


def call(session, name, args=None):
    response = session.tool({"name": name, "arguments": {} if args is None else args})
    if response["isError"]:
        raise Problem(response["content"][0]["text"])
    return json.loads(response["content"][0]["text"])


def update(session, data):
    call(session, "handoff_read")
    return call(session, "handoff_update", data)


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = (Path(folder.name) / "örnek proje").resolve()
        self.root.mkdir()
        self.project = Checkpoints(Store(self.root))
        self.home = self.project.store.home
        self.settings = self.project.settings
        self.settings.parent.mkdir()
        old = Path.cwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.root)

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-B", "-m", "handoff_kit", "--root", str(self.root),
                               "codex", *args], cwd=ROOT, capture_output=True, timeout=15,
                              env={**os.environ, "PYTHONUTF8": "1"})
        self.assertNotIn(b"Traceback", proc.stderr)
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stderr)
        if not ok:
            self.assertFalse(proc.stdout)
            return proc.stderr
        return json.loads(proc.stdout)

    def install(self):
        self.project.install("Reading Queue", "en")
        self.scope = self.project.scope(self.project.registration())
        self.session = Session(self.project, self.scope)

    def event(self, event):
        return self.project.on_event(self.scope, event)

    def seed(self):
        self.install()
        self.event("start")
        update(self.session, FIRST)
        self.event("update")

    def test_one_install_and_removal_preserve_existing_guidance_and_hooks(self):
        agents = self.root / "AGENTS.md"
        hooks = self.settings.with_name("hooks.json")
        for file in (agents, hooks):
            file.write_bytes(b"{}\n")
        self.assertEqual(self.cli("status"), {"installed": False, "enabled": False})
        self.assertFalse(self.home.exists())
        self.assertTrue(self.cli("install", "--name", "Queue", "--lang", "tr")["changed"])
        original = self.settings.read_bytes()
        self.assertFalse(self.cli("install")["changed"])
        self.assertEqual(self.settings.read_bytes(), original)
        self.assertIn(b"[[hooks.PostToolUse]]", original)
        self.assertIn(b"handoff_update", original)
        self.assertIn(b'cwd = "."', original)
        self.assertNotIn(str(self.root).encode(), original)
        self.assertNotIn(b"approval_mode", original)
        self.assertFalse(self.cli("status")["session_start_seen"])
        self.assertTrue(self.cli("uninstall")["changed"])
        self.assertFalse(self.cli("uninstall")["changed"])
        self.assertFalse(self.settings.exists())
        self.assertTrue(self.project.store.draft.exists())
        for file in (agents, hooks):
            self.assertEqual(file.read_bytes(), b"{}\n")

    @unittest.skipUnless(sys.version_info >= (3, 11), "stdlib TOML reader")
    def test_coexists_with_toml_hooks_and_unrelated_later_edits(self):
        import tomllib
        existing = (b'# local preferences\r\n[[hooks.Stop]]\r\n[[hooks.Stop.hooks]]\r\n'
                    b'type="command"\r\ncommand="echo existing"')
        self.settings.write_bytes(existing)
        self.settings.chmod(0o600)
        self.install()
        config = tomllib.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual(len(config["hooks"]["Stop"]), 2)
        self.assertIn("handoff_kit", config["mcp_servers"])
        if os.name != "nt":
            self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)
        with self.settings.open("ab") as out:
            out.write(b"\n# retain this too\n")
        self.project.uninstall()
        self.assertEqual(self.settings.read_bytes(), existing + b"\n# retain this too\n")

    def test_malformed_toml_or_colliding_server_never_overwritten(self):
        for source in (b"bad [", b"[mcp_servers.handoff_kit]\ncommand='existing'\n"):
            self.settings.write_bytes(source)
            self.cli("install", "--name", "Demo", ok=False)
            self.assertEqual(self.settings.read_bytes(), source)
            self.assertFalse(self.home.exists())

    def test_edited_block_revokes_access_but_is_preserved(self):
        self.install()
        edited = self.settings.read_bytes().replace(b"timeout = 30", b"timeout = 20")
        self.settings.write_bytes(edited)
        self.cli("uninstall", ok=False)
        self.assertFalse(self.project.registration()["active"])
        self.assertEqual(self.settings.read_bytes(), edited)
        with self.assertRaises(Problem):
            call(self.session, "handoff_read")

    def test_never_install_in_home_or_global_settings(self):
        with patch.object(Path, "home", return_value=self.root):
            with self.assertRaises(Problem):
                Checkpoints(Store(self.root))
        with patch.dict(os.environ, {"CODEX_HOME": str(self.settings.parent)}):
            with self.assertRaises(Problem):
                Checkpoints(Store(self.root))
        self.assertFalse(self.home.exists())
        self.assertFalse(self.settings.exists())

    def test_cli_hook_ignores_raw_event_and_runs_without_a_model(self):
        self.install()
        env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1"}
        data = json.dumps({"last_assistant_message": SECRET, "transcript_path": "private.txt",
                           "cwd": str(self.root.parent), "prompt": SECRET, "tool_input": SECRET})
        def hook(event):
            result = subprocess.run(
                [sys.executable, "-B", "-m", "handoff_kit", "codex", "event", self.scope, event],
                cwd=self.root, capture_output=True, encoding="utf-8", env=env, input=data, timeout=15)
            self.assertEqual(result.returncode, 0)
            self.assertNotIn(SECRET, result.stderr + result.stdout)
            return json.loads(result.stdout)
        self.assertIn("hookSpecificOutput", hook("start"))
        update(self.session, FIRST)
        self.assertIn("hookSpecificOutput", hook("update"))
        self.assertEqual(self.project.store.clean().revision, 1)
        self.assertEqual(hook("stop"), {})
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(SECRET.encode(), path.read_bytes())

    def test_install_rejects_links_before_initialization(self):
        with self.assertRaises(Problem):
            self.project.install("https://example.invalid/file?sig=demo", "en")
        self.assertFalse(self.home.exists())

    def test_tools_wait_for_initial_start_and_revoke_on_edited_configuration(self):
        self.install()
        with self.assertRaises(Problem):
            call(self.session, "handoff_read")
        self.event("start")
        call(self.session, "handoff_read")
        raw = self.settings.read_bytes()
        self.settings.write_bytes(raw.replace(b"timeout = 30", b"timeout = 20"))
        with self.assertRaises(Problem):
            call(self.session, "handoff_update", FIRST)
        self.assertFalse(self.project.queue.exists())

    def test_pending_update_prevents_stale_export_and_manual_save(self):
        self.seed()
        update(self.session, DELTA)
        for action in (self.project.store.clean, self.project.store.export, self.project.store.checkpoint):
            with self.assertRaises(Problem):
                action()
        self.assertEqual(list(self.home.glob("*.zip")), [])
        self.event("compact")
        self.assertEqual(self.project.store.export()[1].revision, 2)

    def test_file_links_are_rejected(self):
        target = self.root / "target"
        target.write_bytes(b"")
        try:
            self.settings.symlink_to(target)
        except OSError:
            self.skipTest("Symbolic links unavailable")
        self.cli("install", "--name", "Queue", ok=False)
        self.assertFalse(self.home.exists())
        self.assertEqual(target.read_bytes(), b"")

    def test_scoped_to_exact_root_even_when_copied(self):
        self.install()
        other = self.root.parent / "other"
        shutil.copytree(self.root, other)
        wrong = Checkpoints(Store(other))
        with self.assertRaises(Problem):
            wrong.on_event(self.scope, "start")
        os.chdir(other)
        with self.assertRaises(Problem):
            wrong.on_event(self.scope, "start")
        with self.assertRaises(Problem):
            call(self.session, "handoff_read")
        self.assertFalse(wrong.registration()["started"])

    def test_empty_sessions_never_fabricate_notes_and_edit_without_update_warns(self):
        self.install()
        start = self.event("start")["hookSpecificOutput"]
        self.assertEqual(start["hookEventName"], "SessionStart")
        self.assertIn("handoff_update", start["additionalContext"])
        self.assertTrue(self.project.status()["session_start_seen"])
        self.assertIn("handoff_update", self.event("edit")["hookSpecificOutput"]["additionalContext"])
        self.assertTrue(self.project.status()["edit_unconfirmed"])
        for event in ("stop", "interrupt", "compact"):
            out = self.event(event)
            self.assertIn("systemMessage", out)
            self.assertNotIn("decision", out)
        self.assertIsNone(self.project.store.latest())

    def test_hook_materializes_fresh_decision_and_never_replays(self):
        self.seed()
        self.event("edit")
        self.assertTrue(update(self.session, DELTA)["queued"])
        self.assertEqual(self.project.store.latest().revision, 1)
        self.assertNotIn(NOTE["text"].encode(), self.project.store.draft.read_bytes())
        self.assertIn("revision 2", self.event("update")["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.project.status()["edit_unconfirmed"])
        self.assertEqual(self.project.store.clean().state["decisions"][-1], DELTA["decisions"][0])
        self.assertFalse(update(self.session, DELTA)["queued"])
        self.event("stop")
        self.assertEqual(self.project.store.clean().revision, 2)

    def test_each_recovery_event_completes_an_approved_update_once(self):
        self.seed()
        for i, event in enumerate(("compact", "stop", "end", "interrupt", "start"), 2):
            row = dict(NOTE, text="Milestone " + str(i))
            update(self.session, {"status": row})
            self.event(event)
            self.event(event)
            self.assertEqual(self.project.store.clean().revision, i)
            self.assertEqual(self.project.store.clean().state["status"], row)
            self.assertNotIn(row["text"], str(self.event("start")))

    def test_concurrent_reader_stale_and_manual_edits_preserved(self):
        self.seed()
        other = Session(self.project, self.scope)
        call(other, "handoff_read")
        update(self.session, DELTA)
        with self.assertRaises(Problem):
            call(other, "handoff_update", {"status": NOTE})
        self.event("stop")
        call(other, "handoff_read")
        update(self.session, {"status": NOTE})
        self.event("update")
        with self.assertRaises(Problem):
            call(other, "handoff_update", {"next": [NOTE]})
        update(self.session, {"next": [NOTE]})
        raw = self.project.store.draft.read_bytes() + b" "
        self.project.store.draft.write_bytes(raw)
        with self.assertRaises(Problem):
            self.event("compact")
        self.assertEqual(self.project.store.draft.read_bytes(), raw)
        self.assertTrue(self.project.queue.exists())

    def test_writer_lock_and_tampered_pending_update(self):
        self.seed()
        update(self.session, DELTA)
        with self.project.store.lock(), self.assertRaises(Problem):
            self.event("stop")
        raw = self.project.queue.read_bytes()
        self.project.queue.write_bytes(raw.replace(b"Preserve order", b"Discard order"))
        with self.assertRaises(Problem):
            self.event("stop")
        self.assertEqual(self.project.store.latest().revision, 1)
        with self.assertRaises(Problem):
            self.project.store.clean()

    def test_interrupted_between_revision_and_draft_is_recoverable(self):
        self.seed()
        update(self.session, DELTA)
        with patch("handoff_kit.storage._replace", side_effect=OSError("simulated power failure")):
            with self.assertRaises(OSError):
                self.event("update")
        self.assertTrue(self.project.queue.exists())
        self.event("start")
        self.assertEqual(self.project.store.clean().revision, 2)
        self.assertFalse(self.project.queue.exists())

    def test_manual_automation_and_legacy_hook_do_not_own_codex_queue(self):
        from handoff_kit.automation import Automation, hook
        self.seed()
        old = Automation(self.project.store)
        self.assertFalse(old.status()["enabled"])
        old.enable(False, "en")
        update(self.session, DELTA)
        self.assertEqual(hook(self.root), {})
        self.project.uninstall()
        self.assertTrue(old.status()["enabled"])
        self.assertTrue(self.project.queue.exists())
        self.assertTrue(self.project.status()["queued"])
        self.assertEqual(self.project.store.latest().revision, 1)
        with self.assertRaises(Problem):
            self.event("stop")

    def test_no_secrets_raw_input_unknown_keys_or_network(self):
        with patch("socket.socket", side_effect=AssertionError("no network")):
            self.seed()
            with self.assertRaises(Problem):
                call(self.session, "handoff_update", DELTA)
            for data in ({"transcript": "raw"}, {"root": "other"}, {"next": []},
                         {"changes": DEMO["changes"]},
                         {"status": dict(NOTE, text="https://example.invalid/private?sig=short")},
                         {"status": dict(NOTE, text="demo@example.invalid")},
                         {"status": dict(NOTE, text=SECRET)}):
                with self.assertRaises(Problem) as error:
                    update(self.session, data)
                self.assertNotIn(SECRET, str(error.exception))
                self.assertFalse(self.project.queue.exists())
            self.event("stop")
            self.assertEqual(self.project.store.clean().revision, 1)

    def test_protocol_requires_initialization_and_rejects_oversized_or_duplicate_input(self):
        from io import BytesIO
        self.install()
        output = BytesIO()
        request = b'{"jsonrpc":"2.0","id":3,"method":"tools/list"}\n'
        source = BytesIO(request + b'{"id":4,"id":4}\n' + b"A" * 140000 + b"\n" + request)
        serve(self.project, self.scope, source, output)
        responses = [json.loads(row) for row in output.getvalue().splitlines()]
        self.assertEqual([row["error"]["code"] for row in responses], [-32600, -32700])
        self.assertFalse(self.project.queue.exists())
