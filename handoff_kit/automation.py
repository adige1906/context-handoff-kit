"""Opt-in checkpoints from deliberately supplied summaries, never host events."""

import os
import re
import sys

from .archive import build
from .model import FIELDS, MAX_STATE, Problem, check_text, decode, digest, encode, template, validate
from .privacy import has_link
from .storage import Store, _check_base, _directory, _metadata, _replace, _write, read


def add_commands(commands):
    group = commands.add_parser("auto", help="opt in to local milestone checkpoints")
    sub = group.add_subparsers(dest="operation", required=True)
    enable = sub.add_parser("enable", help="enable after init, optionally create absent AGENTS.md")
    enable.add_argument("--agents", action="store_true", help="create AGENTS.md only if absent")
    guide = sub.add_parser("instructions", help="print guidance for an agent or existing AGENTS.md")
    for cmd in (enable, guide):
        cmd.add_argument("--lang", choices=("en", "tr"), default="en")
    sub.add_parser("disable", help="disable and remove only unchanged kit-created guidance")
    sub.add_parser("status", help="show the last verified revision and current draft digest")
    record = sub.add_parser("record", help="merge one short JSON update from stdin and checkpoint")
    record.add_argument("--if-draft", required=True, help="draft_digest from auto status")
    record.add_argument("--defer", action="store_true", help="authorize this draft for a hook or flush")
    sub.add_parser("flush", help="checkpoint only an unchanged deferred update")
    sub.add_parser("hooks", help="print optional Codex hook definitions for review")
    sub.add_parser("hook", help="nonblocking Codex event handler, ignores stdin")


def instructions(lang):
    return template("AUTO.tr.md" if lang == "tr" else "AUTO.md")


def _summary(head):
    if head:
        return {"revision": head.revision, "digest": head.digest, "saved_at": head.saved_at}
    return None


def _change(row):
    # Keep the portable format unchanged, including the generated Markdown.
    if not row.keys() & {"before", "after", "reason"}:
        return row
    for field in ("text", "before", "after", "reason"):
        check_text(row.get(field), "changes." + field)
    item = row.copy()
    item["text"] += (f" | Before: {item.pop('before')} | After: {item.pop('after')}"
                     f" | Reason: {item.pop('reason')}")
    return item


def _retire(existing, labels, replacements):
    if (type(labels) is not list or not 1 <= len(labels) <= 100
            or type(replacements) is not list or not replacements):
        raise Problem("Supply old decision labels and at least one replacement decision.")
    remaining = existing.copy()
    for label in labels:
        check_text(label, "supersede_decisions")
        matches = [row for row in remaining if row["text"] == label]
        if len(matches) != 1:
            raise Problem("Each old decision must match exactly one saved decision.")
        remaining.remove(matches[0])
    if any(row in replacements for row in existing if row not in remaining):
        raise Problem("A retired decision cannot also be supplied as its own replacement.")
    if not any(row not in existing for row in replacements):
        raise Problem("Include a new decision when retiring a previous one.")
    return remaining


def merge(state, changes):
    """Merge a narrow update without dropping prior task state or evidence."""
    if type(changes) is not dict or not changes or changes.keys() - FIELDS.keys() - {"supersede_decisions"}:
        raise Problem("Supply a nonempty JSON object with project fields only.")
    result = state.copy()
    changes = changes.copy()
    if "supersede_decisions" in changes:
        result["decisions"] = _retire(state["decisions"], changes.pop("supersede_decisions"),
                                      changes.get("decisions"))
    for key, value in changes.items():
        if key == "project":
            if type(value) is not dict:
                raise Problem("Expected project fields.")
            result[key] = {**state[key], **value}
        elif key in ("status", "next"):
            result[key] = value
        else:
            if type(value) is not list or len(value) > 100:
                raise Problem(f"Expected up to 100 entries in {key}.")
            rows = result[key] = list(result[key])
            seen = set()
            for row in value:
                if type(row) is not dict:
                    raise Problem(f"Expected an object in {key}.")
                if key == "changes":
                    row = _change(row)
                if key != "tasks":
                    if row not in rows:
                        rows.append(row)
                    continue
                name = row.get("text")
                matches = [i for i, task in enumerate(rows) if task["text"] == name]
                if type(name) is not str or name in seen or len(matches) > 1:
                    raise Problem("Task updates require a unique text label.")
                seen.add(name)
                if matches:
                    rows[matches[0]] = row
                else:
                    rows.append(row)
    # A fresh change must not inherit a ref (or a passing check) for older code.
    if result["changes"] != state["changes"] and "code_ref" not in changes.get("project", {}):
        result["project"] = dict(result["project"], code_ref="unknown")
    return result


class Automation:
    def __init__(self, store):
        self.store = store
        self.control = store.home / "AUTO.json"
        self.agents = store.home.parent / "AGENTS.md"

    def config(self):
        if _metadata(self.store.home) is None:
            return None
        _directory(self.store.home)
        if _metadata(self.control) is None:
            return None
        raw = read(self.control, 1024)
        data = decode(raw)
        if (type(data) is not dict or set(data) != {"agents", "pending"}
                or data["agents"] not in (None, "en", "tr")
                or (data["pending"] is not None and (
                    type(data["pending"]) is not str or not re.fullmatch("[a-f0-9]{64}", data["pending"])))
                or encode(data) != raw):
            raise Problem("Invalid local AUTO.json. Review the opt-in configuration.")
        return data

    def enable(self, agents, lang):
        with self.store.lock():
            _directory(self.store.revisions)
            read(self.store.draft, MAX_STATE)
            config = self.config()
            if config is None:
                config = {"agents": None, "pending": None}
                _write(self.control, encode(config))
            guide = "unchanged"
            if agents and not os.path.lexists(self.agents):
                _write(self.agents, instructions(lang).encode())
                _replace(self.control, encode(dict(config, agents=lang)), encode(config))
                guide = "created"
            return {"enabled": True, "agents": guide, "next": "Review auto instructions for this thread."}

    def disable(self):
        removed = False
        with self.store.lock():
            config = self.config()
            if config:
                self.control.unlink()
                if config["agents"]:
                    try:
                        own = read(self.agents, MAX_STATE) == instructions(config["agents"]).encode()
                    except (Problem, OSError):
                        own = False
                    if own:
                        self.agents.unlink()
                        removed = True
        return {"enabled": False, "removed_agents": removed}

    def inspect_draft(self, config, head):
        raw = read(self.store.draft, MAX_STATE)
        state = decode(raw)
        # Only init's exact skeleton may be completed without a baseline.
        if not head and type(state) is dict and type(state.get("project")) is dict:
            blank = decode(template("STATE.json").encode())
            blank["project"]["name"] = state["project"].get("name")
            if state == blank:
                check_text(blank["project"]["name"], "project.name")
                if raw == encode(blank):
                    return raw, dict(blank, requirements=[], tasks=[], next=[]), "initial"
        validate(state)
        _check_base(state, head)
        if head and state == head.next_draft():
            return raw, state, "clean"
        if config and config["pending"] == digest(raw):
            return raw, state, "pending"
        return raw, state, "unsaved"

    def status(self):
        config = self.config()
        if _metadata(self.store.home) is None:
            return {"enabled": False, "draft": "missing", "latest": None, "draft_digest": None}
        head = self.store.latest()
        info = {"enabled": bool(config), "latest": _summary(head)}
        try:
            raw, _, kind = self.inspect_draft(config, head)
        except Problem as exc:
            return dict(info, draft="invalid", draft_digest=None, issue=str(exc))
        return dict(info, draft=kind, draft_digest=digest(raw))

    def write(self, changes=None, expected=None, defer=False):
        with self.store.lock():
            config = self.config()
            if not config:
                raise Problem("Local automatic checkpoints are disabled.")
            self.store.check_pending()
            head = self.store.latest()
            raw, state, kind = self.inspect_draft(config, head)
            if expected is not None:
                if expected != digest(raw):
                    raise Problem("Draft changed. Review the latest status and notes before merging.")
                if kind == "unsaved":
                    raise Problem("Review and checkpoint the current draft before recording updates.")
                if type(changes) is dict and "supersede_decisions" in changes and kind != "clean":
                    raise Problem("Save pending decisions before replacing them.")
                updated = merge(state, changes)
            else:
                if kind not in ("clean", "pending"):
                    raise Problem("No matching deferred update. Preserve manual edits for review.")
                updated = state

            clean = bool(head and updated == head.next_draft())
            snap = head if clean else build(updated)
            # A local file label suffices even when a link's signature is short.
            if has_link(encode(updated).decode()):
                raise Problem("Privacy check blocked a link. Use a short local reference.")
            # Validate rendering, privacy and headroom before changing the draft.
            if updated != state:
                data = encode(updated)
                _replace(self.store.draft, data, raw)
                raw = data
            if not clean and not defer:
                self.store.save_locked(raw, snap)
                head = snap
            marker = digest(raw) if defer and not clean else None
            if marker != config["pending"]:
                _replace(self.control, encode(dict(config, pending=marker)), encode(config))
            return {"latest": _summary(head), "created": not clean and not defer,
                    "pending": marker is not None}


def hook(root):
    # Codex may supply a transcript path, session IDs and a message on stdin.
    # Do not even parse the envelope. Only a deliberate local --defer opts in.
    try:
        auto = Automation(Store(root))
        if (auto.config() or {}).get("pending"):
            saved = auto.write()
            if saved["created"]:
                return {"systemMessage": f"Local handoff saved at revision {saved['latest']['revision']}."}
        return {}
    except (Problem, OSError, RuntimeError, UnicodeError):
        return {"systemMessage": "Handoff not confirmed. Review context-handoff auto status locally."}


def run(args):
    op = args.operation
    if op == "instructions":
        return instructions(args.lang).rstrip()
    if op == "hooks":
        handler = {"type": "command", "command": "context-handoff auto hook", "timeout": 30}
        return {"hooks": {event: [{"hooks": [handler]}] for event in ("PreCompact", "Stop")}}
    if op == "hook":
        return hook(args.root)
    auto = Automation(Store(args.root))
    if op == "enable":
        return auto.enable(args.agents, args.lang)
    if op == "disable":
        return auto.disable()
    if op == "status":
        return auto.status()
    if op == "record":
        data = sys.stdin.buffer.read(MAX_STATE + 1)
        if len(data) > MAX_STATE:
            raise Problem("Update exceeds 64 KiB.")
        return auto.write(decode(data), args.if_draft, args.defer)
    return auto.write()
