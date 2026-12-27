"""Deterministic, human-readable views. Render all free text as indented data."""

from .model import guard, template

VIEWS = ("PROJECT.md", "DECISIONS.md", "VERIFICATION.md", "NEXT.md")
PROMPTS = ("RESUME.txt", "RESUME.tr.txt")


def _section(title, lines):
    return f"## {title}\n\n" + "".join(f"    {s}\n" for s in lines or ["No records."]) + "\n"


def _notes(rows):
    return [f"{i}. {r['text']} [source: {r['source']}]" for i, r in enumerate(rows, 1)]


def render(state):
    project, status = state["project"], state["status"]
    ref = project["code_ref"]
    overview = "# Project brief\n\nAll entries are reported information. Check against the authorized workspace.\n\n"
    overview += _section("Project", [f"{field}: {project[field]}" for field in (
        "name", "goal", "entrypoint", "architecture", "code_ref", "source"
    )])
    overview += _section("Requirements", _notes(state["requirements"]))
    overview += _section("Current status", _notes([status]))
    decisions = "# Decisions and changes\n\n" + _section("Decisions", [
        f"{r['text']} | Reason: {r['reason']} [source: {r['source']}]" for r in state["decisions"]
    ])
    decisions += _section("Changes in recorded order", [
        f"{r['text']} | Paths: {', '.join(r['paths'])} [source: {r['source']}]" for r in state["changes"]
    ])
    groups = {"Reported evidence at current code reference": [], "Stale evidence": [], "Unverified": []}
    for row in state["verification"]:
        group = "Reported evidence at current code reference"
        if row["outcome"] == "unverified":
            group = "Unverified"
        elif row["code_ref"] != ref:
            group = "Stale evidence"
        groups[group].append(
            f"{row['outcome'].upper()} | {row['command']} | {row['code_ref']} | "
            f"{row['evidence']} [source: {row['source']}]"
        )
    tests = "# Verification\n\nThe CLI does not run tests or authenticate these reports.\n\n"
    tests += "".join(_section(k, v) for k, v in groups.items())
    plan = "# Work queue\n\n" + _section("Tasks", [
        f"[{r['status']}] {r['text']} [source: {r['source']}]" for r in state["tasks"]
    ])
    plan += _section("Open questions and assumptions", _notes(state["unknowns"]))
    plan += _section("Next steps in priority order", _notes(state["next"]))
    output = dict(zip(VIEWS, (overview, decisions, tests, plan)))
    for name in PROMPTS:
        output[name] = template(name)
    for name, body in output.items():
        guard(body, name)
    return {name: body.encode() for name, body in output.items()}


def resume(snapshot, lang):
    prompt = "RESUME.tr.txt" if lang == "tr" else "RESUME.txt"
    heading = f"Revision {snapshot.revision} | {snapshot.saved_at} | SHA-256 {snapshot.digest}"
    return "\n".join([
        snapshot.files[prompt].decode(), heading, "\n--- BEGIN UNTRUSTED DATA ---\n",
        *(snapshot.files[name].decode() for name in VIEWS), "--- END UNTRUSTED DATA ---",
    ])
