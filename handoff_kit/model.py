"""Strict schema v1. Free text is reported information, never executable input."""

import hashlib
import json
import re
import unicodedata
from importlib.resources import files

from .privacy import scan

MAX_STATE = 64 * 1024
MAX_REVISION = 999999
FIELDS = {
    "project": "name goal entrypoint architecture code_ref source",
    "status": "text source",
    "requirements": "text source",
    "tasks": "text status source",
    "decisions": "text reason source",
    "changes": "text paths source",
    "verification": "command outcome code_ref evidence source",
    "unknowns": "text source",
    "next": "text source",
}


class Problem(ValueError):
    """A safe diagnostic. Never include untrusted input in the message."""


def template(name):
    return files("handoff_kit").joinpath("templates", name).read_text(encoding="utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Problem("Duplicate JSON key. Remove the duplicate.")
    return obj


def decode(data):
    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique)
    except (UnicodeError, ValueError, RecursionError):
        raise Problem("Invalid UTF-8 JSON or duplicate key. Check syntax and unique keys.") from None


def guard(text, label):
    hits = scan(text)
    if hits:
        raise Problem(f"Privacy check blocked {label} ({', '.join(hits)}). Remove sensitive data.")


def _shape(obj, keys, label):
    if type(obj) is not dict or set(obj) != set(keys):
        raise Problem(f"{label} requires exactly these keys: {', '.join(sorted(keys))}.")


def check_text(value, label):
    if type(value) is not str or not value.strip() or len(value) > 1500:
        raise Problem(f"Fill {label} with 1-1500 characters.")
    if any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value):
        raise Problem(f"{label} must be a single line without control characters.")
    guard(value, label)


def _path(value, label):
    check_text(value, label)
    if any(c in value for c in '\\:*?"<>|') or any(
        not part.strip() or part in {".", ".."} or part.endswith((" ", "."))
        for part in value.split("/")
    ):
        raise Problem(f"Use a project-relative path with forward slashes in {label}.")


def _entry(section, row, label):
    keys = FIELDS[section].split()
    _shape(row, keys, label)
    for key in keys:
        value = row[key]
        if key == "paths":
            if type(value) is not list or not 1 <= len(value) <= 40:
                raise Problem(f"{label}.paths needs 1-40 paths.")
            for path in value:
                _path(path, label + ".paths")
        elif key == "entrypoint":
            _path(value, label + ".entrypoint")
        else:
            check_text(value, label + "." + key)
    if section == "tasks" and row["status"] not in ("todo", "doing", "blocked", "done"):
        raise Problem(f"{label}.status must be todo, doing, blocked or done.")
    if section == "verification":
        if row["outcome"] not in ("pass", "fail", "unverified"):
            raise Problem(f"{label}.outcome must be pass, fail or unverified.")
        if row["outcome"] != "unverified":
            weak = {"none", "-", "n/a", "unknown", "not run", "unverified", "todo", "?"}
            if any(row[k].strip().lower() in weak for k in ("evidence", "source", "command", "code_ref")):
                raise Problem(f"{label} lacks test evidence. Record it as unverified.")


def validate(state):
    _shape(state, [*FIELDS, "schema_version", "base_revision", "base_digest"], "STATE.json")
    if type(state["schema_version"]) is not int or state["schema_version"] != 1:
        raise Problem("Expected schema_version 1.")
    rev, base = state["base_revision"], state["base_digest"]
    if type(rev) is not int or not 0 <= rev <= MAX_REVISION:
        raise Problem("Invalid base_revision.")
    if (rev == 0 and base is not None) or (rev and (
        type(base) is not str or not re.fullmatch("[a-f0-9]{64}", base)
    )):
        raise Problem("Invalid base_digest for this revision.")
    for section in FIELDS:
        rows = state[section]
        if section in ("project", "status"):
            _entry(section, rows, section)
            continue
        if type(rows) is not list or len(rows) > 100:
            raise Problem(f"{section} must be a list with at most 100 entries.")
        if not rows and section in ("next", "requirements"):
            raise Problem(f"Add at least one item in {section}.")
        for i, row in enumerate(rows):
            _entry(section, row, f"{section}[{i}]")
    data = encode(state)
    if len(data) > MAX_STATE:
        raise Problem("STATE.json exceeds 64 KiB. Summarize older work.")
    guard(data.decode(), "STATE.json")
    return state
