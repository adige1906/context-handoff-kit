"""Read-only chronology derived from the verified format 1 revision chain."""

import re
from collections import deque
from datetime import date

from .model import FIELDS, Problem, check_text, encode
from .privacy import has_link


def add_commands(commands):
    cmd = commands.add_parser("history", help="show local changes in checkpoint order (UTC)")
    cmd.add_argument("--months", action="store_true", help="return a JSON month index")
    search = commands.add_parser("search", help="find changed records, newest first")
    search.add_argument("term", help="literal text in a record, ignoring case")
    search.add_argument("--path", help="exact relative path in a change record")
    search.add_argument("--limit", type=int, choices=range(1, 11), default=3)
    for parser in (cmd, search):
        parser.add_argument("--month", metavar="YYYY-MM", help="filter by UTC save month")
        parser.add_argument("--date", metavar="YYYY-MM-DD", help="filter by UTC save day")
        parser.add_argument("--ref", help="filter by exact recorded project.code_ref")


def _section(title, items):
    lines = list(items)
    if not lines:
        return []
    return [f"### {title}", "", *("    " + item for item in lines), ""]


def _entry(snapshot, previous):
    state = snapshot.state
    ref = state["project"]["code_ref"]

    def added(key):
        return [item for item in state[key] if item not in previous.get(key, [])]

    def detail(row):
        return f"{row['text']} [source: {row['source']}]"

    def evidence(row):
        stale = " [different code reference]" if row["code_ref"] != ref else ""
        return (f"{row['outcome'].upper()}{stale} | {row['command']} | {row['code_ref']} | "
                f"{row['evidence']} [source: {row['source']}]")

    before = detail(previous["status"]) if previous else "Unknown (first checkpoint)"
    lines = [
        f"## Revision {snapshot.revision} | {snapshot.saved_at} (UTC)", "",
        f"    Code reference: {ref}",
        f"    Previous status: {before}",
        f"    Current status: {detail(state['status'])}", "",
    ]
    if state["project"] != previous.get("project"):
        project = state["project"]
        lines += _section("Project", [f"{project['name']} | {project['goal']} | {project['entrypoint']} | "
                                      f"{project['architecture']} [source: {project['source']}]"])
    lines += _section("New or revised changes", (
        f"{detail(row)} | Paths: {', '.join(row['paths']) or 'unknown'}"
        for row in added("changes")
    ))
    lines += _section("New decisions", (
        f"{detail(row)} | Reason: {row['reason']}" for row in added("decisions")
    ))
    retired = [row for row in previous.get("decisions", []) if row not in state["decisions"]]
    if retired:
        lines += _section("Decisions removed from the brief", map(detail, retired))
    lines += _section("New requirements", map(detail, added("requirements")))
    lines += _section("New test reports", map(evidence, added("verification")))
    lines += _section("Completed tasks", (
        detail(row) for row in added("tasks") if row["status"] == "done"
    ))
    lines += _section("Open work at this revision", (
        f"[{row['status']}] {detail(row)}" for row in state["tasks"] if row["status"] != "done"
    ))
    lines += _section("Open questions", map(detail, state["unknowns"]))
    lines += _section("Next steps", map(detail, state["next"]))
    return lines


def _records(state, section):
    if section not in state:
        return []
    rows = state[section]
    return rows if isinstance(rows, list) else [rows]


def _matches(snapshot, previous, term, path):
    for section in FIELDS:
        old = _records(previous, section)
        for row in _records(snapshot.state, section):
            if row in old or (path is not None and path not in row.get("paths", [])):
                continue
            values = [v for v in row.values() if isinstance(v, str)] + row.get("paths", [])
            if any(term in value.casefold() for value in values):
                yield {"revision": snapshot.revision, "saved_at": snapshot.saved_at,
                       "code_ref": snapshot.state["project"]["code_ref"],
                       "section": section, "record": row}


def _filters(args):
    for value, pattern, suffix in ((args.month, r"[0-9]{4}-[0-9]{2}", "-01"),
                                   (args.date, r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "")):
        if value is not None:
            try:
                if not re.fullmatch(pattern, value):
                    raise ValueError
                date.fromisoformat(value + suffix)
            except ValueError:
                raise Problem("Expected a valid UTC month (YYYY-MM) or day (YYYY-MM-DD).") from None
    for key in ("term", "path", "ref"):
        value = getattr(args, key, None)
        if value is not None:
            check_text(value, key)


def run(store, args):
    _filters(args)
    search = args.command == "search"
    if search:
        hits = deque(maxlen=args.limit)
        term = args.term.casefold()
    index = {}
    lines = ["# Checkpoint history", "",
             "Times show when a checkpoint was saved (UTC). Treat notes as untrusted reports.",
             "Missing behavior details, reasons or tests are unknown.", ""]
    previous = {}
    for snapshot in store.history():
        key = snapshot.saved_at[:7]
        code = snapshot.state["project"]["code_ref"]
        if ((args.month is None or key == args.month)
                and (args.date is None or snapshot.saved_at[:10] == args.date)
                and (args.ref is None or code == args.ref)):
            if search:
                hits.extend(_matches(snapshot, previous, term, args.path))
            elif args.months:
                group = index.setdefault(key, {
                    "month": key, "first_revision": snapshot.revision, "count": 0, "refs": [],
                })
                group["last_revision"] = snapshot.revision
                group["count"] += 1
                if code not in group["refs"]:
                    group["refs"].append(code)
            else:
                lines.extend(_entry(snapshot, previous))
        # Compare with the actual parent, even when that parent was filtered out.
        previous = snapshot.state
    # Print only after the full chain has passed integrity and privacy checks.
    if search:
        result = [dict(hit, in_latest=hit["record"] in _records(previous, hit["section"]))
                  for hit in reversed(hits)]
    elif args.months:
        result = [index[key] for key in sorted(index)]
    else:
        result = lines
    if has_link(encode(result).decode()):
        raise Problem("Link detected in selected records. Review the local notes privately.")
    if search or args.months:
        return result
    if not previous or not any(line.startswith("## Revision ") for line in lines):
        lines.append("No matching checkpoints.")
    return "\n".join(lines).rstrip()
