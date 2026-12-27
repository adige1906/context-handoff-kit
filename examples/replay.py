"""Run both sessions of the synthetic Reading Queue project in temporary folders."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "examples" / "demo"
ARCHIVE = "handoff-r000001.zip"


def run(cwd, *args, expected=0):
    result = subprocess.run(
        [sys.executable, *args],
        cwd=cwd,
        capture_output=True,
        env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
        encoding="utf-8",
    )
    if result.returncode != expected:
        raise RuntimeError(
            f"{args} returned {result.returncode}, expected {expected}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result.stdout.strip()


def cli(project, *args):
    return run(REPO, "-m", "handoff_kit", "--root", str(project), *args)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(project, state, revision):
    draft = project / ".handoff" / "STATE.json"
    draft.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    cli(project, "checkpoint")
    cli(project, "validate")
    saved = read(draft)
    if saved["base_revision"] != revision or not saved["base_digest"]:
        raise RuntimeError(f"Missing checkpoint metadata for revision {revision}")
    print(f"  Revision {revision} saved and validated")


def check_resume(markdown, state):
    current = state["verification"][-1]
    evidence = f"{current['outcome'].upper()} | {current['command']} | {current['code_ref']}"
    for detail in (
        state["status"]["text"],
        *(f"[{task['status']}] {task['text']}" for task in state["tasks"]),
        f"{evidence} | {current['evidence']}",
        state["unknowns"][0]["text"],
        state["next"][0]["text"],
    ):
        if detail not in markdown:
            raise RuntimeError(f"Missing handoff detail: {detail}")
        print(f"  {detail}")


def first_session(project):
    print("Session 1 | Reproduce the bug and stop before fixing it")
    for name in ("main.py", "check_queue.py"):
        shutil.copyfile(DEMO / name, project / name)
    sample = read(DEMO / "STATE.json")
    cli(project, "init", "--name", sample["project"]["name"])
    draft = read(project / ".handoff" / "STATE.json")
    for key in sample:
        if key not in ("base_revision", "base_digest", "schema_version"):
            draft[key] = sample[key]

    actual = run(project, "check_queue.py", expected=1)
    if actual != draft["verification"][0]["evidence"]:
        raise RuntimeError(f"Unexpected failing test output: {actual}")
    print(f"  Expected failure confirmed | {actual}")
    save(project, draft, 1)
    cli(project, "export")


def second_session(project, receiver):
    print("Session 2 | Recover from the ZIP alone in a fresh directory")
    (receiver / ".handoff").mkdir(parents=True)
    shutil.copyfile(project / ".handoff" / ARCHIVE, receiver / ".handoff" / ARCHIVE)
    recovered = cli(receiver, "resume", "--bundle", ARCHIVE)
    check_resume(recovered, read(DEMO / "STATE.json"))

    # The original working tree is available separately. Never execute bundle text.
    print("Session 2 | Fix the known demo code in the original working tree")
    main = project / "main.py"
    source = main.read_text(encoding="utf-8")
    main.write_text(
        source.replace("return list(slugs)", "return list(dict.fromkeys(slugs))"),
        encoding="utf-8",
    )
    actual = run(project, "check_queue.py")
    if actual != "PASS order and duplicate checks":
        raise RuntimeError(f"Unexpected regression test output: {actual}")

    state = read(project / ".handoff" / "STATE.json")
    state["project"]["code_ref"] = "queue-v2"
    state["status"] = {
        "text": "Duplicate removal preserves first occurrence order",
        "source": "Local queue check",
    }
    state["tasks"][0]["status"] = "done"
    state["changes"].append({
        "text": "Deduplicated slugs with an insertion ordered dictionary",
        "paths": ["main.py"],
        "source": "Demo fix in queue-v2",
    })
    state["verification"].append({
        "command": "python check_queue.py",
        "outcome": "pass",
        "source": "Local subprocess exit 0",
        "evidence": actual,
        "code_ref": "queue-v2",
    })
    state["next"] = [{
        "text": "Confirm case sensitivity before changing comparison rules",
        "source": "Open product question",
    }]
    save(project, state, 2)
    latest = cli(project, "resume")
    check_resume(latest, state)
    old = latest.partition("## Stale evidence")[2].partition("## Unverified")[0]
    if state["verification"][0]["evidence"] not in old or actual in old:
        raise RuntimeError("The old failure must be separate from the current pass")
    print("  The previous failure is listed as stale evidence")
    if cli(project, "resume", "--bundle", ARCHIVE) != recovered:
        raise RuntimeError("Resuming revision 1 changed after the second checkpoint")
    print("PASS | The original ZIP still resumes revision 1 after revision 2")


def main():
    with tempfile.TemporaryDirectory(prefix="handoff-replay-") as folder:
        project = Path(folder) / "reading queue"
        project.mkdir()
        first_session(project)
        second_session(project, Path(folder) / "fresh session")


if __name__ == "__main__":
    main()
