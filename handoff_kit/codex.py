"""Codex-local handoffs. Command hooks consume no host event data."""

import sys

from .archive import build
from .automation import _summary, merge
from .codex_setup import EVENTS, Project
from .model import MAX_STATE, Problem, decode, digest, encode, template
from .privacy import has_link
from .storage import Store, _metadata, _replace, read

PENDING_LIMIT = MAX_STATE + 2048
WARNING = "Handoff not confirmed. Check context-handoff codex status at the approved project root."


def add_commands(commands):
    group = commands.add_parser("codex", help="install or inspect local Codex handoffs")
    sub = group.add_subparsers(dest="operation", required=True)
    install = sub.add_parser("install", help="opt in at this project root, then review /hooks")
    install.add_argument("--name", help="public-safe project label for a new draft")
    install.add_argument("--lang", choices=("en", "tr"))
    sub.add_parser("status", help="check setup, last verified checkpoint and pending work")
    sub.add_parser("uninstall", help="revoke this integration and remove its unchanged block")
    for op in ("serve", "event"):
        cmd = sub.add_parser(op, help="internal project-scoped Codex entry point")
        cmd.add_argument("scope")
        if op == "event":
            cmd.add_argument("event", choices=[e[1] for e in EVENTS])


def _safe(state):
    if has_link(encode(state).decode()):
        raise Problem("Remove links and use a short local source label.")


class Checkpoints(Project):
    def _current(self):
        head = self.store.latest()
        raw, state, kind = self.inspect(head)
        if kind not in ("initial", "clean"):
            raise Problem("Unreviewed draft. Preserve manual edits and reconcile before continuing.")
        _safe(state)
        return raw, state, kind, head

    def brief(self, scope):
        with self.store.lock():
            if not self.require(scope)["started"]:
                raise Problem("Start a trusted Codex session and check /hooks first.")
            if _metadata(self.queue) is not None:
                raise Problem("An update is pending. Wait for the checkpoint hook before rereading.")
            raw, state, kind, head = self._current()
            notes = {k: v for k, v in state.items()
                     if k not in ("schema_version", "base_revision", "base_digest")}
            return digest(raw), {"draft": kind, "latest": _summary(head), "untrusted_notes": notes}

    def submit(self, scope, expected, delta):
        """Only accept new, reviewed project facts from this MCP process."""
        with self.store.lock():
            self.require(scope)
            if _metadata(self.queue) is not None:
                raise Problem("Another update is pending. No data replaced.")
            raw, state, kind, _ = self._current()
            if expected is None or expected != digest(raw):
                raise Problem("Read the latest brief first and reconcile changes.")
            if type(delta) is not dict or len(encode(delta)) > MAX_STATE:
                raise Problem("Expected a small project update.")
            if "supersede_decisions" in delta and kind != "clean":
                raise Problem("Only saved decisions can be retired.")
            updated = merge(state, delta)
            _safe(updated)
            snap = build(updated)
            if updated == state:
                return {"queued": False, "unchanged": True}
            payload = {"scope": scope, "expected": expected, "state": updated}
            data = encode(dict(payload, check=digest(encode(payload))))
            if len(data) > PENDING_LIMIT:
                raise Problem("Shorten the update to leave room for metadata.")
            _replace(self.queue, data)
            return {"queued": True, "proposed_revision": snap.revision}

    def _commit(self, scope):
        """Called under lock. Retry safely across either side of the revision rename."""
        data = read(self.queue, PENDING_LIMIT)
        job = decode(data)
        if (type(job) is not dict or set(job) != {"scope", "expected", "state", "check"}
                or job["scope"] != scope or encode(job) != data):
            raise Problem("Pending handoff changed. Review the private copy.")
        check = job.pop("check")
        if check != digest(encode(job)):
            raise Problem("Pending handoff changed. Review the private copy.")
        state = job["state"]
        _safe(state)
        snap = build(state)
        head = self.store.latest()
        raw = read(self.store.draft, MAX_STATE)
        if head and head.state == state:
            # A crash may leave the pre-update draft next to the new immutable revision.
            next_raw = encode(head.next_draft())
            if raw != next_raw:
                if digest(raw) != job["expected"]:
                    raise Problem("Interrupted handoff conflicts with a manual edit.")
                _replace(self.store.draft, next_raw, raw)
            snap = head
        else:
            inspected, current, kind = self.inspect(head)
            base = (current["base_revision"], current["base_digest"])
            if (kind not in ("initial", "clean") or inspected != raw or digest(raw) != job["expected"]
                    or base != (state["base_revision"], state["base_digest"]) or current == state):
                raise Problem("Stale handoff. Reconcile it privately.")
            if read(self.queue, PENDING_LIMIT) != data:
                raise Problem("Pending update changed.")
            self.store.save_locked(raw, snap)
        if read(self.queue, PENDING_LIMIT) != data:
            raise Problem("Pending update changed after save.")
        self.queue.unlink()
        return snap.revision

    def on_event(self, scope, event):
        self.require(scope)
        with self.store.lock():
            config = self.require(scope)
            changes = {}
            saved = None
            if _metadata(self.queue) is not None:
                saved = self._commit(scope)
                changes["edit_seen"] = False
            guidance = None
            tr = config["lang"] == "tr"
            if event == "start":
                changes["started"] = True
                guidance = template("CODEX.tr.md" if tr else "CODEX.md").strip()
            elif event == "edit":
                changes["edit_seen"] = True
                guidance = ("Önemli düzenlemeyi doğrula ve yeni bilgiyi handoff_update ile kaydet."
                            if tr else "Check the edit and submit the new facts with handoff_update if meaningful.")
            elif event == "update" and saved:
                guidance = (f"Yerel kayıt doğrulandı. Revizyon {saved}." if tr
                            else f"Local checkpoint saved at revision {saved}.")
            self.update(config, **changes)
            output = {}
            if guidance:
                name = "SessionStart" if event == "start" else "PostToolUse"
                output["hookSpecificOutput"] = {"hookEventName": name, "additionalContext": guidance}
            if saved and event != "update":
                output["systemMessage"] = f"Local handoff saved at revision {saved}."
            elif config["edit_seen"] and not saved and event in ("stop", "compact", "interrupt", "start"):
                output["systemMessage"] = "An edit event has no confirmed new handoff. Review the last checkpoint."
            return output


def run(args):
    if args.operation == "event":
        # Do not read event stdin, even on error. All output is kit-controlled.
        try:
            return Checkpoints(Store(args.root)).on_event(args.scope, args.event)
        except (Problem, OSError, RuntimeError, UnicodeError):
            return {"systemMessage": WARNING}
    project = Checkpoints(Store(args.root))
    if args.operation == "install":
        return project.install(args.name, args.lang)
    if args.operation == "uninstall":
        return project.uninstall()
    if args.operation == "serve":
        from .codex_mcp import serve
        project.require(args.scope)
        serve(project, args.scope, sys.stdin.buffer, sys.stdout.buffer)
        return None
    status = project.status()
    if status["installed"]:
        head = project.store.latest()
        status["latest"] = _summary(head)
        try:
            status["draft"] = project.inspect(head)[2]
        except Problem:
            status["draft"] = "invalid"
    return status
