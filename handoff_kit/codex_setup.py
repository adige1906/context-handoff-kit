"""One project, one reversible Codex configuration block. Never grant trust."""

import json
import os
import re
import secrets
import sys
from pathlib import Path

from .automation import Automation
from .model import MAX_STATE, Problem, decode, digest, encode
from .privacy import has_link
from .storage import _directory, _metadata, _replace, read

BEGIN = "# >>> context-handoff-kit v1 >>>"
END = "# <<< context-handoff-kit v1 <<<"
SERVER = "handoff_kit"
EVENTS = (
    ("SessionStart", "start", ""),
    ("PostToolUse", "edit", "^apply_patch$"),
    ("PostToolUse", "update", "handoff_update$"),
    ("PreCompact", "compact", ""),
    ("Stop", "stop", ""),
    ("Interrupt", "interrupt", ""),
    ("SessionEnd", "end", ""),
)


def config_block(scope, python):
    """Use an installed module in isolated mode. Never import the working tree."""
    args = ["-I", "-B", "-m", "handoff_kit", "codex"]
    lines = [
        "", BEGIN, f"[mcp_servers.{SERVER}]", f'command = "{python}"',
        "args = " + json.dumps(args + ["serve", scope]),
        'cwd = "."',  # Launch the CLI at the authorized root. The scope is checked again.
        'enabled_tools = ["handoff_read", "handoff_update"]',
    ]
    for event, operation, matcher in EVENTS:
        lines.extend(["", f"[[hooks.{event}]]"])
        if matcher:
            lines.append(f'matcher = "{matcher}"')
        command = " ".join([python, *args, "event", scope, operation])
        lines.extend([f"[[hooks.{event}.hooks]]", 'type = "command"',
                      f'command = "{command}"',
                      "timeout = 3" if operation in ("interrupt", "end") else "timeout = 30"])
    return ("\n".join([*lines, END, ""])).encode()


def _check_toml(original, block):
    if BEGIN.encode() in original or END.encode() in original:
        raise Problem("An existing integration block needs review.")
    if len(original) + len(block) > MAX_STATE:
        raise Problem("Project config.toml is too large to edit safely.")
    if not original.strip():
        return
    try:
        import tomllib
    except ImportError:
        raise Problem("Use Python 3.11+ for setup beside existing TOML settings.") from None
    try:
        settings = tomllib.loads(original.decode())
        if SERVER in settings.get("mcp_servers", {}):
            raise Problem("A handoff_kit server already exists. Check project config.toml.")
        tomllib.loads((original + block).decode())
    except (ValueError, TypeError, RecursionError):
        raise Problem("Existing TOML or server conflicts with setup. Project config was preserved.") from None


def _scope(root, salt):
    # A copied configuration and marker cannot opt in another directory.
    return digest(os.fsencode(os.path.normcase(str(root))) + b"\0" + salt.encode())[:32]


class Project:
    def __init__(self, store):
        self.store = store
        self.root = store.home.parent
        self.settings = self.root / ".codex" / "config.toml"
        home = Path.home().resolve()
        codex_home = Path(os.environ.get("CODEX_HOME") or home / ".codex").resolve()
        if (self.root in (home, self.root.parent, codex_home)
                or self.settings.parent == codex_home):
            raise Problem("Choose a project directory separate from home and global Codex settings.")
        self.marker = store.home / "CODEX.json"
        self.queue = store.home / "CODEX_PENDING.json"

    def registration(self):
        if _metadata(self.store.home) is None:
            return None
        _directory(self.store.home)
        if _metadata(self.marker) is None:
            return None
        raw = read(self.marker, 1024)
        config = decode(raw)
        flags = {"active", "created_file", "started", "edit_seen"}
        if (type(config) is not dict or config.keys() != flags | {"lang", "salt", "python"}
                or any(type(config[k]) is not bool for k in flags)
                or config["lang"] not in ("en", "tr") or config["python"] not in ("python", "python3")
                or type(config["salt"]) is not str or not re.fullmatch("[0-9a-f]{32}", config["salt"])
                or encode(config) != raw):
            raise Problem("Invalid local Codex registration. Review CODEX.json.")
        return config

    def scope(self, config):
        return _scope(self.root, config["salt"])

    def inspect(self, head):
        return Automation(self.store).inspect_draft(None, head)

    def require(self, scope):
        config = self.registration()
        if not config or not config["active"] or self.scope(config) != scope or self.root != Path.cwd().resolve():
            raise Problem("This Codex integration is inactive here. Start at the approved project root.")
        if (self._config_bytes() or b"").count(self.block(config)) != 1:
            raise Problem("The registered Codex configuration has changed. Review it locally.")
        return config

    def update(self, config, **fields):
        new = dict(config, **fields)
        if new != config:
            _replace(self.marker, encode(new), encode(config))

    def _config_bytes(self):
        if _metadata(self.settings.parent) is None:
            return None
        _directory(self.settings.parent)
        if _metadata(self.settings) is None:
            return None
        return read(self.settings, MAX_STATE)

    def block(self, config):
        return config_block(self.scope(config), config["python"])

    def status(self):
        config = self.registration()
        if not config:
            result = {"installed": False, "enabled": False}
            if _metadata(self.store.home) is not None and _metadata(self.queue) is not None:
                result["queued"] = True
            return result
        installed = (self._config_bytes() or b"").count(self.block(config)) == 1
        return {"installed": installed, "enabled": installed and config["active"],
                "lang": config["lang"], "session_start_seen": config["started"],
                "edit_unconfirmed": config["edit_seen"], "queued": _metadata(self.queue) is not None}

    def install(self, name, lang):
        # Check config conflicts before creating any project files.
        if name and has_link(name):
            raise Problem("Use a public-safe name without links.")
        original = self._config_bytes()
        if self.registration() is None:
            _check_toml(original or b"", config_block("0" * 32, "python3"))
        if _metadata(self.store.home) is None:
            if not name:
                raise Problem("Supply --name for first-time setup.")
            self.store.init(name)
        with self.store.lock():
            config = self.registration()
            if config and config["active"]:
                if not self.status()["installed"]:
                    raise Problem("Managed configuration changed or moved. Review before reinstalling.")
                if lang and config["lang"] != lang:
                    raise Problem("Uninstall before changing the guidance language.")
                return {**self.status(), "changed": False}
            if _metadata(self.queue) is not None:
                raise Problem("Review the outstanding private update before installing.")
            _, state, kind = self.inspect(self.store.latest())
            if has_link(encode(state).decode()):
                raise Problem("Review existing links before enabling Codex.")
            if kind not in ("initial", "clean"):
                raise Problem("Review unsaved project notes before enabling Codex.")
            python = "python3" if Path(sys.executable).name.startswith("python3") else "python"
            new = {"active": False, "lang": lang or "en", "created_file": original is None,
                   "salt": secrets.token_hex(16), "python": python, "started": False, "edit_seen": False}
            block = self.block(new)
            _check_toml(original or b"", block)
            self.settings.parent.mkdir(mode=0o700, exist_ok=True)
            _directory(self.settings.parent)
            _replace(self.marker, encode(new), None if not config else encode(config))
            # The registration remains inert until the exact block has been added.
            _replace(self.settings, (original or b"") + block, original)
            self.update(new, active=True)
        return {**self.status(), "changed": True,
                "next": "Restart local Codex at this root. Review project trust, /hooks and /mcp."}

    def uninstall(self):
        if self.registration() is None:
            return {"enabled": False, "changed": False}
        with self.store.lock():
            config = self.registration()
            if not config:
                return {"enabled": False, "changed": False}
            self.update(config, active=False)
            old = self._config_bytes()
            block = self.block(config)
            if old is not None and old.count(block) != 1:
                raise Problem("Disabled. Review the edited block in .codex/config.toml. No config removed.")
            if old is not None:
                remaining = old.replace(block, b"", 1)
                if remaining or not config["created_file"]:
                    _replace(self.settings, remaining, old)
                elif read(self.settings, MAX_STATE) == old:
                    self.settings.unlink()
            self.marker.unlink()
            return {"enabled": False, "changed": True, "queued": _metadata(self.queue) is not None}
