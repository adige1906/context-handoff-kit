"""Build both release ZIPs from an explicit source list. Run from the source tree."""

import hashlib
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]
TEMPLATES = (
    "CODEX.md", "CODEX.tr.md",
    "AGENTS.md", "HANDOFF.md", "QUICKSTART.md", "RESUME.txt", "RESUME.tr.txt",
    "START.tr.txt", "STATE.json", "AUTO.md", "AUTO.tr.md",
)
SOURCES = (
    ".gitattributes", ".github/workflows/test.yml", ".gitignore", "CHANGELOG.md", "CONTRIBUTING.md",
    "handoff_kit/codex.py", "handoff_kit/codex_setup.py", "handoff_kit/codex_mcp.py",
    "tests/test_codex.py", "examples/codex_replay.py", "docs/CODEX.md",
    "handoff_kit/history.py", "tests/test_history.py",
    "handoff_kit/automation.py", "tests/test_auto.py", "examples/auto_replay.py",
    "LICENSE", "README.md", "README.tr.md", "SECURITY.md", "docs/ECOSYSTEM.md", "docs/FORMAT.md",
    "examples/demo/README.md", "examples/demo/STATE.json", "examples/demo/main.py",
    "examples/demo/check_queue.py", "examples/replay.py", "examples/usage_adapter.py",
    "handoff_kit/__init__.py", "handoff_kit/__main__.py", "handoff_kit/archive.py",
    "handoff_kit/budget.py", "handoff_kit/cli.py", "handoff_kit/model.py", "handoff_kit/privacy.py",
    "handoff_kit/render.py", "handoff_kit/storage.py", "pyproject.toml", "scripts/release.py",
    "tests/test_budget.py", "tests/test_cli.py", "tests/test_format.py", "tests/test_privacy.py",
    *(f"handoff_kit/templates/{name}" for name in TEMPLATES),
)


def release(label, entries):
    name = f"context-handoff-kit-{VERSION}-{label}"
    path = DIST / (name + ".zip")
    with zipfile.ZipFile(path, "w") as archive:
        for local, target in sorted(entries.items()):
            content = (ROOT / local).read_bytes()
            info = zipfile.ZipInfo(f"{name}/{target}", (2000, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(entries):
            raise RuntimeError("ZIP verification failed")
    print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, len(entries), "files")


if __name__ == "__main__":
    DIST.mkdir(exist_ok=True)
    release("source", {path: path for path in SOURCES})
    release("prompts", {
        **{f"handoff_kit/templates/{name}": name for name in TEMPLATES},
        "LICENSE": "LICENSE",
        "examples/demo/STATE.json": "EXAMPLE.json",
    })
