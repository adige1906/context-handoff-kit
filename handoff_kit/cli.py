"""CLI boundary. JSON summaries except for prompts and Markdown views."""

import argparse
import json
import sys

from . import __version__, automation, codex, history
from .archive import build
from .budget import evaluate
from .model import Problem, template
from .render import resume
from .storage import Store


def _usage(parser):
    parser.add_argument("--used", type=int, help="current context units occupied")
    parser.add_argument("--limit", type=int, help="current context capacity, same units")
    parser.add_argument("--thresholds", default="70,85,95", help="prepare,checkpoint,handoff percentages")
    parser.add_argument("--source", choices=("manual", "provider"), default="manual",
                        help="caller-declared origin of the counts")


def parser():
    cli = argparse.ArgumentParser(prog="context-handoff", description="Version a project brief locally.")
    cli.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    cli.add_argument("--root", default=".", help="approved existing project directory (default: current)")
    commands = cli.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create .handoff/STATE.json without touching project files")
    init.add_argument("--name", required=True, help="short public-safe project label")
    start = commands.add_parser("start", help="print starter instructions to review or paste")
    start.add_argument("--lang", choices=("en", "tr"), default="en")
    _usage(commands.add_parser("budget", help="classify explicit current-context counters"))
    save = commands.add_parser("checkpoint", help="validate and save a changed draft")
    choice = save.add_mutually_exclusive_group()
    choice.add_argument("--expect", type=int, help="require this draft base revision")
    choice.add_argument("--recover", action="store_true", help="repair a matching draft after an interrupted save")
    _usage(save)
    check = commands.add_parser("validate", help="check draft and history or a standalone bundle")
    restart = commands.add_parser("resume", help="print trusted stock prompt followed by untrusted project data")
    restart.add_argument("--lang", choices=("en", "tr"), default="en")
    for cmd in (check, restart):
        cmd.add_argument("--bundle", metavar="handoff-rNNNNNN.zip", help="exact filename in .handoff")
        cmd.add_argument("--digest", help="pin the expected manifest SHA-256 from a trusted source")
    commands.add_parser("export", help="write a reviewed checkpoint as a deterministic ZIP in .handoff")
    commands.add_parser("log", help="list verified local revisions, even if the draft is incomplete")
    automation.add_commands(commands)
    codex.add_commands(commands)
    history.add_commands(commands)
    return cli


def _summary(snap):
    return {"revision": snap.revision, "digest": snap.digest, "saved_at": snap.saved_at}


def run(args):
    command = args.command
    if command == "codex":
        return codex.run(args)
    if command == "auto":
        return automation.run(args)
    if command == "start":
        return template("START.tr.txt" if args.lang == "tr" else "AGENTS.md").rstrip()
    if command in ("budget", "checkpoint"):
        try:
            budget = evaluate(args.used, args.limit, args.thresholds, args.source)
        except ValueError as exc:
            raise Problem(str(exc)) from None
        if command == "budget":
            return budget
    store = Store(args.root)
    if command in ("history", "search"):
        return history.run(store, args)
    if command == "init":
        store.init(args.name)
        return {"draft": ".handoff/STATE.json", "next": "Fill the draft, then run checkpoint."}
    if command == "checkpoint":
        snap, created = store.checkpoint(args.expect, args.recover)
        return {**_summary(snap), "created": created, "budget": budget}
    if command == "export":
        name, snap = store.export()
        return {**_summary(snap), "bundle": ".handoff/" + name}
    if command == "log":
        return [_summary(snap) for snap in store.history()]
    if args.bundle is not None:
        snap = store.bundle(args.bundle)
    elif command == "validate":
        _, state, snap = store.current()
        if not snap or state != snap.next_draft():
            if args.digest is not None:
                raise Problem("Cannot verify a digest for an unsaved draft.")
            build(state)  # Include rendering, privacy and next-draft size in preflight.
            return {"valid": True, "checkpoint_required": True, "base_revision": state["base_revision"]}
    else:
        snap = store.clean()
    if args.digest is not None and args.digest != snap.digest:
        raise Problem("Digest mismatch. Confirm the intended revision with the sender.")
    if command == "validate":
        return {**_summary(snap), "valid": True, "checkpoint_required": False}
    return resume(snap, args.lang)


def main():
    args = parser().parse_args()
    try:
        output = run(args)
        if output is None:  # The MCP server owns stdout.
            return 0
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(output if isinstance(output, str) else json.dumps(output, ensure_ascii=False))
        return 0
    except Problem as exc:
        print(f"error: {exc}", file=sys.stderr)
    except (OSError, RuntimeError, UnicodeError):
        print("error: I/O failure. Check project directory, file types and permissions.", file=sys.stderr)
    return 1
