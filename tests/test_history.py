"""Exercise the history CLI across UTC boundaries using synthetic revisions."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from handoff_kit.archive import build
from handoff_kit.model import decode
from handoff_kit.storage import Store

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "demo" / "STATE.json"
TIMES = ("2024-12-31T23:59:59Z", "2025-01-01T00:00:00Z",
         "2025-01-31T23:59:59Z", "2025-02-01T00:00:00Z")
CHANGE = {
    "text": "Normalize queue input", "source": "Synthetic review", "paths": ["main.py"],
    "before": "Whitespace retained", "after": "Whitespace discarded",
    "reason": "Ignore accidental padding",
}


class HistoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = Store(self.root)
        self.store.init("Demo")
        self.store.draft.write_bytes(SAMPLE.read_bytes())
        self.first = decode(SAMPLE.read_bytes())
        self.save(self.first, 0)

    def cli(self, *args, data="", fails=False):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "handoff_kit", "--root", str(self.root), *args],
            cwd=ROOT, capture_output=True, encoding="utf-8", input=data, timeout=30,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertNotIn("Traceback", result.stderr)
        if fails:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def save(self, state, index):
        with self.store.lock():
            self.store.save_locked(self.store.draft.read_bytes(), build(state, saved_at=TIMES[index]))

    def timeline(self):
        state = decode(self.store.draft.read_bytes())
        state["project"]["code_ref"] = "queue-v2"
        state["status"]["text"] = "Ordering reviewed"
        state["changes"].append({"text": "Added ordering check", "source": "Review",
                                 "paths": ["check_queue.py"]})
        state["decisions"].append({"text": "Keep input order", "reason": "Predictable display",
                                   "source": "Demo brief"})
        state["verification"].append(dict(state["verification"][0], code_ref="queue-v2",
                                          outcome="unverified", evidence="Waiting for review"))
        state["next"][0]["text"] = "Repeat the ordering check"
        self.save(state, 1)
        state = decode(self.store.draft.read_bytes())
        state["project"]["code_ref"] = "queue-v20"
        state["status"]["text"] = "Ordering confirmed"
        state["verification"].append(dict(state["verification"][0], code_ref="queue-v20",
                                          outcome="pass", evidence="Order preserved in demo"))
        self.save(state, 2)
        state = decode(self.store.draft.read_bytes())
        state["changes"][-1]["text"] = "Corrected ordering check"
        self.save(state, 3)

    def test_month_index_tracks_utc_boundaries(self):
        self.timeline()
        self.assertEqual(json.loads(self.cli("history", "--months")), [
            {"month": "2024-12", "first_revision": 1, "last_revision": 1,
             "count": 1, "refs": ["queue-v1"]},
            {"month": "2025-01", "first_revision": 2, "last_revision": 3,
             "count": 2, "refs": ["queue-v2", "queue-v20"]},
            {"month": "2025-02", "first_revision": 4, "last_revision": 4,
             "count": 1, "refs": ["queue-v20"]},
        ])

    def test_history_preserves_edits_without_repeating_unchanged_notes(self):
        self.timeline()
        text = self.cli("history")
        positions = [text.index(t) for t in TIMES]
        self.assertEqual(positions, sorted(positions))
        for number, timestamp in enumerate(TIMES, 1):
            self.assertIn(f"Revision {number} | {timestamp}", text)
        for note in (self.first["changes"][0]["text"], "Added ordering check",
                     "Corrected ordering check", "Keep input order", "Predictable display"):
            self.assertEqual(text.count(note), 1)
        for detail in ("queue-v1", "queue-v2", "queue-v20", self.first["verification"][0]["evidence"],
                       "Waiting for review", "Order preserved in demo", "Clarify case sensitivity",
                       "Repeat the ordering check"):
            self.assertIn(detail, text)
        for outcome in ("fail", "unverified", "pass"):
            self.assertIn(outcome, text.lower())

    def test_filters_use_exact_ref_and_unfiltered_predecessor(self):
        self.timeline()
        january = self.cli("history", "--month", "2025-01")
        self.assertIn(TIMES[1], january)
        self.assertIn(TIMES[2], january)
        self.assertNotIn(TIMES[0], january)
        self.assertNotIn(TIMES[3], january)
        self.assertNotIn(self.first["changes"][0]["text"], january)
        self.assertIn(self.first["status"]["text"], january)
        self.assertIn("Ordering reviewed", january)
        exact = self.cli("history", "--ref", "queue-v2")
        self.assertIn(TIMES[1], exact)
        self.assertNotIn(TIMES[2], exact)
        self.assertNotIn(TIMES[3], exact)
        filtered = self.cli("history", "--month", "2025-01", "--ref", "queue-v20")
        self.assertIn(TIMES[2], filtered)
        self.assertIn("Ordering reviewed", filtered)
        self.assertNotIn("Added ordering check", filtered)
        for index in (0, 1, 3):
            self.assertNotIn(TIMES[index], filtered)

    def test_invalid_month_and_tampered_excluded_revision_print_no_history(self):
        for month in ("2025-13", "2025-00", "2025-1", "2025-01-02"):
            self.cli("history", "--month", month, fails=True)
        self.timeline()
        (self.store.revisions / "000004" / "NEXT.md").write_bytes(b"altered")
        self.cli("history", "--month", "2024-12", fails=True)
        self.cli("history", "--months", fails=True)

    def search(self, term, *options):
        return json.loads(self.cli("search", term, *options))

    def test_search_returns_matching_edits_once_with_provenance(self):
        self.timeline()
        hits = self.search("DeRiNg ChE", "--path", "check_queue.py")
        self.assertEqual([hit["revision"] for hit in hits], [4, 2])
        self.assertEqual([hit["saved_at"] for hit in hits], [TIMES[3], TIMES[1]])
        self.assertEqual([hit["code_ref"] for hit in hits], ["queue-v20", "queue-v2"])
        self.assertEqual([hit["in_latest"] for hit in hits], [True, False])
        self.assertEqual([hit["record"]["text"] for hit in hits],
                         ["Corrected ordering check", "Added ordering check"])
        for hit in hits:
            self.assertEqual(hit["section"], "changes")
            self.assertEqual(hit["record"]["source"], "Review")
            self.assertEqual(hit["record"]["paths"], ["check_queue.py"])
        self.assertEqual(self.search("ordering check", "--path", "main.py"), [])
        self.assertEqual(self.search("ordering check", "--path", "queue.py"), [])
        self.assertEqual(self.search("Predictable display", "--path", "main.py"), [])

    def test_search_uses_exact_filters_and_unfiltered_latest(self):
        self.timeline()
        args = ("--path", "check_queue.py")
        old = self.search("ordering check", *args, "--date", "2025-01-01", "--ref", "queue-v2")
        self.assertEqual([hit["revision"] for hit in old], [2])
        self.assertFalse(old[0]["in_latest"])
        self.assertEqual(self.search("ordering check", *args, "--month", "2025-01"), old)
        self.assertEqual(self.search("ordering check", *args, "--ref", "queue-v2"), old)
        self.assertEqual(self.search("ordering check", *args, "--date", "2025-01-31"), [])
        self.assertEqual(self.search("ordering check", *args, "--month", "2025-02",
                                     "--ref", "queue-v2"), [])
        self.assertEqual(self.search("predictable display", "--month", "2025-02"), [])
        self.assertEqual(self.search("PREDICTABLE DISPLAY")[0]["record"]["text"], "Keep input order")

    def test_search_orders_and_limits_results(self):
        self.timeline()
        hits = self.search("ordering", "--limit", "10")
        self.assertGreater(len(hits), 3)
        revisions = [hit["revision"] for hit in hits]
        self.assertEqual(revisions, sorted(revisions, reverse=True))
        self.assertEqual(self.search("ordering"), hits[:3])
        self.assertEqual(self.search("ordering", "--limit", "1"), hits[:1])

    def test_search_never_reads_unsaved_notes_or_returns_partial_results(self):
        self.timeline()
        marker = "unpublished-demo-note"
        draft = decode(self.store.draft.read_bytes())
        draft["decisions"][0]["text"] = marker
        self.store.draft.write_text(json.dumps(draft), encoding="utf-8")
        self.assertEqual(self.search(marker), [])
        self.assertTrue(self.search("pure function")[0]["in_latest"])
        self.store.draft.write_bytes(b"{")
        self.assertEqual(self.search("pure function")[0]["revision"], 1)
        (self.store.revisions / "000004" / "STATE.json").write_bytes(b"{}")
        self.cli("search", "pure function", "--month", "2024-12", "--limit", "1", fails=True)
        self.cli("search", "ordering", fails=True)

    def test_search_rejects_invalid_dates_and_limits_without_echoing_query(self):
        self.cli("search", fails=True)
        marker = "synthetic-query"
        for option, value in (("--limit", "0"), ("--limit", "11"), ("--date", "2025-02-29"),
                              ("--date", "2025-1-01"), ("--month", "2025-13")):
            error = self.cli("search", marker, option, value, fails=True)
            self.assertNotIn(marker, error)

    def test_superseded_decision_remains_searchable_but_is_not_current(self):
        self.timeline()
        self.cli("auto", "enable")
        sha = json.loads(self.cli("auto", "status"))["draft_digest"]
        old = self.first["decisions"][0]
        new = {"text": "Move queue processing into a service", "reason": "Share logic across clients",
               "source": "Synthetic design review"}
        delta = {"supersede_decisions": [old["text"]], "decisions": [new]}
        self.cli("auto", "record", "--if-draft", sha, data=json.dumps(delta))
        hits = self.search("Queue Processing")
        self.assertEqual([hit["revision"] for hit in hits], [5, 1])
        self.assertEqual([hit["in_latest"] for hit in hits], [True, False])
        self.assertEqual([hit["record"] for hit in hits], [new, old])
        self.assertTrue(all(hit["section"] == "decisions" for hit in hits))
        current = self.cli("resume")
        self.assertIn(new["text"], current)
        self.assertIn("Keep input order", current)
        self.assertNotIn(old["text"], current)

    def test_decision_replacement_requires_exact_unique_targets_and_new_rows(self):
        self.cli("auto", "enable")
        sha = json.loads(self.cli("auto", "status"))["draft_digest"]
        original = self.store.draft.read_bytes()
        old = self.first["decisions"][0]["text"]
        new = [dict(self.first["decisions"][0], text="Revise queue processing")]
        for delta in (
            {"supersede_decisions": [old]},
            {"supersede_decisions": [old], "decisions": []},
            {"supersede_decisions": [old], "decisions": self.first["decisions"]},
            {"supersede_decisions": [old, old], "decisions": new},
            {"supersede_decisions": [old.lower()], "decisions": new},
            {"supersede_decisions": [old, "Missing decision"], "decisions": new},
        ):
            self.cli("auto", "record", "--if-draft", sha, data=json.dumps(delta), fails=True)
            self.assertEqual(self.store.draft.read_bytes(), original)
        self.assertEqual(len(list(self.store.history())), 1)

    def test_search_withholds_even_short_legacy_links_and_rejects_sensitive_queries(self):
        state = decode(self.store.draft.read_bytes())
        marker = "demo?sig=small"
        state["decisions"].append(dict(state["decisions"][0], text="Legacy link " + marker))
        self.save(state, 1)
        for args in (("search", "legacy link"), ("history",)):
            self.assertNotIn(marker, self.cli(*args, fails=True))
        self.assertEqual(len(self.search("pure function")), 1)
        query = "sk-" + "X" * 24
        self.assertNotIn(query, self.cli("search", query, fails=True))

    def test_unlabelled_change_does_not_inherit_a_version(self):
        self.cli("auto", "enable")
        for _ in range(2):
            sha = json.loads(self.cli("auto", "status"))["draft_digest"]
            self.cli("auto", "record", "--if-draft", sha, data=json.dumps({"changes": [CHANGE]}))
        self.assertEqual(len(list(self.store.history())), 2)
        self.assertEqual(self.search("Normalize queue input")[0]["code_ref"], "unknown")
        self.assertIn("Normalize queue input", self.cli("history", "--ref", "unknown"))

    def test_extended_change_survives_standard_zip_and_resume(self):
        self.cli("auto", "enable")
        sha = json.loads(self.cli("auto", "status"))["draft_digest"]
        self.cli("auto", "record", "--if-draft", sha, data=json.dumps({"changes": [CHANGE]}))
        self.cli("export")
        name = "handoff-r000002.zip"
        with zipfile.ZipFile(self.store.home / name) as bundle:
            state = decode(bundle.read("STATE.json"))
        self.assertEqual(state["schema_version"], 1)
        row = state["changes"][-1]
        self.assertEqual(set(row), {"text", "source", "paths"})
        self.assertEqual(row["paths"], CHANGE["paths"])
        self.assertEqual(row["source"], CHANGE["source"])
        resumed = self.cli("resume", "--bundle", name)
        history = self.cli("history")
        for key in ("text", "before", "after", "reason"):
            self.assertIn(CHANGE[key], row["text"])
            self.assertIn(CHANGE[key], resumed)
            self.assertIn(CHANGE[key], history)

    def test_extended_change_requires_complete_safe_details(self):
        self.cli("auto", "enable")
        sha = json.loads(self.cli("auto", "status"))["draft_digest"]
        original = self.store.draft.read_bytes()
        marker = "X" * 24
        for key in ("before", "after", "reason"):
            partial = CHANGE.copy()
            del partial[key]
            for row in (partial, {**CHANGE, key: "  "}, {**CHANGE, key: 1},
                        {**CHANGE, key: "sk-" + marker}):
                error = self.cli("auto", "record", "--if-draft", sha,
                                 data=json.dumps({"changes": [row]}), fails=True)
                self.assertNotIn(marker, error)
                self.assertEqual(self.store.draft.read_bytes(), original)
        self.assertEqual(len(list(self.store.history())), 1)
