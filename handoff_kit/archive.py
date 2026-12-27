"""Portable revision format. Never extract, execute or follow bundle contents."""

import io
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone

from .model import MAX_REVISION, MAX_STATE, Problem, decode, digest, encode, validate
from .render import PROMPTS, VIEWS, render

NAMES = ("STATE.json", *VIEWS, *PROMPTS, "MANIFEST.json")
MAX_BUNDLE = 512 * 1024


@dataclass(frozen=True)
class Snapshot:
    revision: int
    saved_at: str
    digest: str
    files: dict[str, bytes]
    state: dict

    def next_draft(self):
        return dict(self.state, base_revision=self.revision, base_digest=self.digest)


def build(state, saved_at=None):
    validate(state)
    revision = state["base_revision"] + 1
    if revision > MAX_REVISION:
        raise Problem("Revision limit reached.")
    if saved_at is None:
        saved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if type(saved_at) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", saved_at):
        raise Problem("Invalid checkpoint timestamp.")
    try:
        datetime.strptime(saved_at, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise Problem("Invalid checkpoint timestamp.") from None
    files = {"STATE.json": encode(state), **render(state)}
    files["MANIFEST.json"] = encode({
        "format": 1,
        "revision": revision,
        "saved_at": saved_at,
        "sha256": {name: digest(data) for name, data in files.items()},
    })
    snapshot = Snapshot(revision, saved_at, digest(files["MANIFEST.json"]), files, state)
    if len(encode(snapshot.next_draft())) > MAX_STATE:
        raise Problem("Reserve space for revision metadata. Shorten the draft.")
    return snapshot


def verify(files):
    manifest = decode(files["MANIFEST.json"])
    if type(manifest) is not dict or type(manifest.get("saved_at")) is not str:
        raise Problem("Invalid manifest.")
    snapshot = build(decode(files["STATE.json"]), manifest["saved_at"])
    if snapshot.files != files:
        raise Problem("Checkpoint integrity failure. Restore an intact copy.")
    return snapshot


def pack(snapshot):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", allowZip64=False) as archive:
        for name in NAMES:
            info = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            archive.writestr(info, snapshot.files[name])
    return buf.getvalue()


def unpack(data):
    try:
        if len(data) > MAX_BUNDLE:
            raise Problem("Bundle is too large.")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if tuple(archive.namelist()) != NAMES:
                raise Problem("Unexpected bundle entries or order.")
            for item in archive.infolist():
                if (item.compress_type != zipfile.ZIP_STORED or item.flag_bits
                        or item.compress_size != item.file_size or item.file_size > 2 * MAX_STATE):
                    raise Problem("Invalid bundle entry.")
            files = {name: archive.read(name) for name in NAMES}
        snapshot = verify(files)
        if data != pack(snapshot):
            raise Problem("Bundle bytes differ from the standard export. Use the original ZIP.")
        return snapshot
    except Problem:
        raise
    except (OSError, ValueError, RuntimeError, EOFError, zipfile.BadZipFile, OverflowError):
        raise Problem("Invalid handoff ZIP. Use the original export.") from None
