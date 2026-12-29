"""Local storage confined to a trusted project root and fixed kit-owned names."""

import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .archive import MAX_BUNDLE, NAMES, build, pack, unpack, verify
from .model import MAX_STATE, Problem, check_text, decode, encode, template, validate


def _metadata(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise Problem("Refusing symbolic links or reparse points in .handoff.")
    return info


def _directory(path):
    info = _metadata(path)
    if info is None or not stat.S_ISDIR(info.st_mode):
        raise Problem(f"Missing or invalid {path.name} directory. Initialize or restore it.")
    return path


def read(path, limit=2 * MAX_STATE):
    info = _metadata(path)
    if info is None or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise Problem(f"Missing, linked or invalid {path.name}. Restore a regular file.")
    if info.st_size > limit:
        raise Problem(f"{path.name} exceeds the size limit.")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Problem(f"{path.name} exceeds the size limit.")
    return data


def _write(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _replace(path, data, previous=None):
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".write-") as folder:
        temp = Path(folder) / "new"
        _write(temp, data)
        if previous is not None:
            # Keep private project configuration private after atomic replacement.
            info = _metadata(path)
            if info is None or read(path, MAX_STATE) != previous:
                raise Problem("Draft changed during checkpoint. Reconcile both versions.")
            os.chmod(temp, stat.S_IMODE(info.st_mode) & 0o777)
        elif _metadata(path) is not None:
            raise Problem("Refusing to overwrite an existing file.")
        os.replace(temp, path)


def _check_base(state, head):
    expected = (head.revision, head.digest) if head else (0, None)
    if (state["base_revision"], state["base_digest"]) != expected:
        raise Problem("Revision conflict. Preserve edits, inspect log and reconcile with the latest checkpoint.")


class Store:
    def __init__(self, root):
        self.home = Path(root).resolve(strict=True) / ".handoff"
        self.draft = self.home / "STATE.json"
        self.revisions = self.home / "revisions"

    def init(self, name):
        check_text(name, "project.name")
        state = decode(template("STATE.json").encode())
        state["project"]["name"] = name
        if _metadata(self.home) is not None:
            raise Problem(".handoff already exists. No changes made.")
        with tempfile.TemporaryDirectory(dir=self.home.parent, prefix=".handoff-init-") as tmp:
            stage = Path(tmp) / ".handoff"
            stage.mkdir(mode=0o700)
            (stage / "revisions").mkdir()
            _write(stage / ".gitignore", b"*\n")
            _write(stage / "STATE.json", encode(state))
            stage.rename(self.home)

    @contextmanager
    def lock(self):
        path = _directory(self.home) / ".lock"
        try:
            with path.open("xb"):
                pass
        except FileExistsError:
            raise Problem("Writer lock exists. Check for an active writer before clearing .handoff/.lock.") from None
        try:
            yield
        finally:
            path.unlink()

    def history(self):
        _directory(self.home)
        root = _directory(self.revisions)
        names = sorted(p.name for p in root.iterdir() if re.fullmatch("[0-9]{6}", p.name))
        head = None
        for n, name in enumerate(names, 1):
            if name != f"{n:06d}":
                raise Problem("Gap in revision history. Restore missing checkpoints.")
            folder = _directory(root / name)
            snap = verify({key: read(folder / key) for key in NAMES})
            _check_base(snap.state, head)
            head = snap
            yield snap

    def latest(self):
        head = None
        for snap in self.history():
            head = snap
        return head

    def check_pending(self):
        if _metadata(self.home) is not None and _metadata(_directory(self.home) / "CODEX_PENDING.json") is not None:
            raise Problem("A Codex update is pending. Review context-handoff codex status first.")

    def current(self, recover=False):
        self.check_pending()
        head = self.latest()
        raw = read(self.draft, MAX_STATE)
        state = validate(decode(raw))
        if recover and head and state == head.state:
            # The revision rename succeeded but the draft update was interrupted.
            state = head.next_draft()
            _replace(self.draft, encode(state), raw)
            raw = encode(state)
        _check_base(state, head)
        return raw, state, head

    def clean(self):
        _, state, head = self.current()
        if not head or state != head.next_draft():
            raise Problem("Unsaved draft. Run checkpoint before exporting or resuming.")
        return head

    def checkpoint(self, expect=None, recover=False):
        with self.lock():
            raw, state, head = self.current(recover=recover)
            if expect is not None and state["base_revision"] != expect:
                raise Problem("Revision conflict. Review the latest draft before retrying.")
            if head and state == head.next_draft():
                return head, False
            if recover:
                raise Problem("No matching interrupted save. Review the draft and checkpoint normally.")
            return self.save_locked(raw, build(state)), True

    def save_locked(self, raw, snap):
        """Commit a validated snapshot under the caller's existing writer lock."""
        with tempfile.TemporaryDirectory(dir=self.revisions, prefix=".save-") as tmp:
            stage = Path(tmp) / "new"
            stage.mkdir()
            for name, data in snap.files.items():
                _write(stage / name, data)
            if read(self.draft, MAX_STATE) != raw:
                raise Problem("Draft changed. Review edits and retry.")
            stage.rename(self.revisions / f"{snap.revision:06d}")
        _replace(self.draft, encode(snap.next_draft()), raw)
        return snap

    def export(self):
        with self.lock():
            snap = self.clean()
            target = self.home / f"handoff-r{snap.revision:06d}.zip"
            data = pack(snap)
            if _metadata(target) is not None:
                if read(target, MAX_BUNDLE) != data:
                    raise Problem("A different bundle exists at this revision. Preserve it and resolve the conflict.")
            else:
                _replace(target, data)
            return target.name, snap

    def bundle(self, name):
        if not re.fullmatch(r"handoff-r[0-9]{6}\.zip", name):
            raise Problem("Use a handoff-rNNNNNN.zip filename inside .handoff.")
        snap = unpack(read(_directory(self.home) / name, MAX_BUNDLE))
        if name != f"handoff-r{snap.revision:06d}.zip":
            raise Problem("Bundle name and revision disagree.")
        return snap
