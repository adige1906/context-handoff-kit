"""Compatibility, adversarial archive and boundary checks for format 1."""

import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from handoff_kit.archive import build, pack, unpack
from handoff_kit.cli import parser, run
from handoff_kit.model import MAX_STATE, Problem, decode, digest, encode, validate
from handoff_kit.storage import Store

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "demo" / "STATE.json"
WHEN = "2026-01-01T00:00:00Z"


class FormatTests(unittest.TestCase):
    def setUp(self):
        self.state = decode(SAMPLE.read_bytes())

    def test_format_one_golden_bytes(self):
        snap = build(self.state, WHEN)
        blob = pack(snap)
        self.assertEqual(digest(blob), "c9b950015a175caa75f6ee19dbf2b5531a30209214dd6ca1dac3c4157e8ecf7e")
        self.assertEqual(snap, unpack(blob))

    def test_repacked_archive_cannot_change_views_or_prompts(self):
        snap = build(self.state, WHEN)
        for name in ("NEXT.md", "RESUME.txt", "RESUME.tr.txt"):
            files = dict(snap.files)
            files[name] += b"untrusted change"
            manifest = decode(files["MANIFEST.json"])
            manifest["sha256"][name] = digest(files[name])
            files["MANIFEST.json"] = encode(manifest)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                for key, content in files.items():
                    archive.writestr(key, content)
            with self.assertRaisesRegex(Problem, "integrity"):
                unpack(buf.getvalue())

    def test_compressed_bundle_rejected(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for key, content in build(self.state, WHEN).files.items():
                archive.writestr(key, content)
        with self.assertRaisesRegex(Problem, "entry"):
            unpack(buf.getvalue())

    def test_reserved_space_in_preflight_and_save(self):
        with tempfile.TemporaryDirectory() as root:
            store = Store(root)
            store.init("Demo")
            rows = self.state["unknowns"]
            while len(encode(self.state)) < MAX_STATE - 20:
                rows.append({"text": "a" * 1450, "source": "demo"})
            excess = len(encode(self.state)) - MAX_STATE + 20
            if excess >= 1450:
                rows.pop()
                rows[-1]["text"] += "a" * (MAX_STATE - 20 - len(encode(self.state)))
            elif excess:
                rows[-1]["text"] = rows[-1]["text"][:-excess]
            data = encode(validate(self.state))
            self.assertEqual(len(data), MAX_STATE - 20)
            store.draft.write_bytes(data)
            for cmd in ("validate", "checkpoint"):
                with self.assertRaisesRegex(Problem, "metadata"):
                    run(parser().parse_args(["--root", root, cmd]))
            self.assertEqual(list(store.history()), [])

    def test_failed_draft_replace_is_recoverable_without_duplicates(self):
        with tempfile.TemporaryDirectory() as root:
            store = Store(root)
            store.init("Demo")
            store.draft.write_bytes(encode(self.state))
            with patch("handoff_kit.storage._replace", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    store.checkpoint()
            self.assertFalse((store.home / ".lock").exists())
            with self.assertRaisesRegex(Problem, "conflict"):
                store.clean()
            restored, created = store.checkpoint(recover=True)
            self.assertFalse(created)
            self.assertEqual(restored.revision, 1)
            self.assertEqual(store.clean(), restored)

    def test_escaped_values_are_checked_after_decoding(self):
        self.state["project"]["source"] = "demo@example.invalid"
        data = encode(self.state).replace(b"@", b"\\u0040")
        self.assertNotIn(b"@", data)
        with self.assertRaisesRegex(Problem, "email"):
            build(decode(data))

    def test_nonportable_paths_are_rejected(self):
        for path in ("C:/private.log", "a\\b.py", "/tmp/private", "x/./y", "x//y", "x/../y"):
            self.state["project"]["entrypoint"] = path
            with self.subTest(path=path), self.assertRaisesRegex(Problem, "relative"):
                validate(self.state)
