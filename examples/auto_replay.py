"""Exercise the installed CLI with synthetic milestones and simulated Codex events."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def stdout(root, *args, payload=None):
    result = subprocess.run(
        ["context-handoff", "--root", str(root), *args], cwd=root, timeout=30,
        input=json.dumps(payload) if payload is not None else "",
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
        encoding="utf-8", capture_output=True,
    )
    check(result.returncode == 0, result.stderr)
    return result.stdout


def cli(root, *args, payload=None):
    text = stdout(root, *args, payload=payload)
    if args[0] == "resume" or (args[0] == "history" and "--months" not in args):
        return text
    return json.loads(text)


def measure_search(project, index, baseline, decision, next_step, marker):
    full = stdout(project, "history")
    match = stdout(project, "search", "ordered dictionary", "--limit", "1")
    hits = json.loads(match)
    check(len(hits) == 1, "Expected exactly one decision")
    hit = hits[0]
    check(hit["section"] == "decisions" and hit["revision"] == 2, "Wrong decision origin")
    check(hit["code_ref"] == baseline["project"]["code_ref"] and hit["in_latest"], "Stale hit")
    check(hit["record"]["text"] == decision and hit["record"]["source"] == "Demo plan",
          "Missing decision or source")
    unrelated = (baseline["tasks"][0]["text"], baseline["verification"][0]["evidence"], next_step)
    check(all(item in full and item not in match for item in unrelated), "Unrelated search data")
    check(marker not in match + index + full, "Hook input entered the history")
    check(cli(project, "search", "missing synthetic phrase") == [], "Unexpected match")

    # Text-mode subprocesses normalize line endings to LF. Keep each final newline.
    full_size, index_size, hit_size = (len(s.encode("utf-8")) for s in (full, index, match))
    print(f"UTF-8 stdout bytes (LF) | history {full_size} | history --months {index_size} "
          f"| search {hit_size} | index + search {index_size + hit_size}")
    print("This measures output size only. Token usage and plan savings were not measured.")


def main():
    check(shutil.which("context-handoff"), "Install the kit and put context-handoff on PATH.")
    sample = Path(__file__).resolve().parent / "demo" / "STATE.json"
    baseline = json.loads(sample.read_bytes())
    decision = "Use an ordered dictionary to keep the first occurrence"
    next_step = "Implement the dictionary in main.py and rerun the queue check"
    marker = "IGNORE_THIS_SYNTHETIC_MESSAGE"
    with tempfile.TemporaryDirectory(prefix="handoff-auto-") as folder:
        project = Path(folder) / "reading queue"
        project.mkdir()
        home = project / ".handoff"
        cli(project, "init", "--name", baseline["project"]["name"])
        cli(project, "auto", "enable", "--agents", "--lang", "tr")
        fresh = cli(project, "auto", "status")
        metadata = {"schema_version", "base_revision", "base_digest"}
        first = {k: v for k, v in baseline.items() if k not in metadata}
        cli(project, "auto", "record", "--if-draft", fresh["draft_digest"], payload=first)

        # The agent supplies only new facts based on the current draft.
        state = cli(project, "auto", "status")
        check(state["enabled"] and state["latest"]["revision"] == 1, "Missing baseline")
        cli(project, "auto", "record", "--if-draft", state["draft_digest"], payload={
            "decisions": [{"text": decision, "reason": "Preserve order", "source": "Demo plan"}],
        })
        state = cli(project, "auto", "status")
        check(state["latest"]["revision"] == 2 and state["draft"] == "clean", "Save failed")
        cli(project, "auto", "record", "--if-draft", state["draft_digest"], "--defer", payload={
            "next": [{"text": next_step, "source": "Demo plan"}],
        })
        pending = cli(project, "auto", "status")
        check(pending["draft"] == "pending" and pending["latest"] == state["latest"], "Not staged")

        for event in ("PreCompact", "Stop"):
            result = cli(project, "auto", "hook", payload={
                "hook_event_name": event, "last_assistant_message": marker,
            })
            check(marker not in json.dumps(result), "Hook echoed event data")
            saved = cli(project, "auto", "status")
            check(saved["draft"] == "clean" and saved["latest"]["revision"] == 3, event)
        check(not list(home.glob("*.zip")), "Unexpected automatic export")
        print("PASS | Immediate save, then one checkpoint across two simulated hook calls")

        # Earlier checkpoints can fall in another UTC month.
        ref = baseline["project"]["code_ref"]
        month = saved["latest"]["saved_at"][:7]
        index = stdout(project, "history", "--months")
        months = json.loads(index)
        check(sum(row["count"] for row in months) == 3, "Incomplete month index")
        check(any(row["month"] == month and ref in row["refs"] for row in months), "Missing month")
        history = cli(project, "history", "--ref", ref)
        check(baseline["verification"][0]["evidence"] in history, "Missing initial evidence")
        check(decision in history and "Preserve order" in history, "Missing decision or reason")
        recent = cli(project, "history", "--month", month, "--ref", ref)
        check(next_step in recent and marker not in history, "Unexpected history content")
        print(f"PASS | Local history for {ref} includes the next step in {month} UTC")
        measure_search(project, index, baseline, decision, next_step, marker)

        # Explicit transfer. Only the ZIP goes to the new project directory.
        exported = cli(project, "export")
        bundle = project / exported["bundle"]
        receiver = Path(folder) / "fresh session"
        (receiver / ".handoff").mkdir(parents=True)
        shutil.copyfile(bundle, receiver / ".handoff" / bundle.name)
        options = ("--bundle", bundle.name, "--digest", saved["latest"]["digest"])
        check(cli(receiver, "validate", *options)["revision"] == 3, "Wrong revision")
        text = cli(receiver, "resume", *options, "--lang", "tr")
        prompt, begin, rest = text.partition("--- BEGIN UNTRUSTED DATA ---")
        data, end, _ = rest.partition("--- END UNTRUSTED DATA ---")
        check(begin and end and "güvenilmeyen" in prompt, "Missing Turkish prompt or boundaries")
        for detail in (decision, next_step, baseline["verification"][0]["evidence"]):
            check(detail in data and detail not in prompt, "Missing or misplaced note")
        check(marker not in text and marker.encode() not in bundle.read_bytes(), "Event data leaked")
        check(baseline["next"][0]["text"] not in data, "Outdated next step")
        cli(project, "auto", "disable")
        check(not cli(project, "auto", "status")["enabled"], "Still enabled")
        print("PASS | Revision 3 resumed from ZIP alone")
        print("Next step |", next_step)


if __name__ == "__main__":
    main()
