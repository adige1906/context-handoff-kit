"""Drive the installed local MCP and hooks without a model, credentials or network."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

MARKER = "SYNTHETIC_EVENT_MUST_NOT_LEAVE_HOST"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def invoke(root, cmd, data=b""):
    result = subprocess.run(cmd, cwd=root, input=data, capture_output=True, timeout=30)
    check(result.returncode == 0, "Check the CLI installation and PATH in this Python environment.")
    check(MARKER.encode() not in result.stdout + result.stderr, "Unexpected host data")
    return result.stdout


def cli(root, *args):
    return json.loads(invoke(root, ["context-handoff", *args]))


def commands(root):
    # Only use the generated command shapes in our own new temporary project.
    config = (root / ".codex/config.toml").read_text(encoding="utf-8")
    check('cwd = "."' in config, "Expected a server scoped to the project directory")
    python = re.search(r'^command = "(python3?)"$', config, re.M)[1]
    prefix = [python, "-I", "-B", "-m", "handoff_kit", "codex"]
    args = json.loads(re.search(r"^args = (.+)$", config, re.M)[1])
    scope = args[-1]
    check(re.fullmatch("[a-f0-9]{32}", scope), "Unexpected scope")
    server = [python, *args]
    check(server == prefix + ["serve", scope], "Unexpected server")
    hooks = {}
    for name in ("start", "edit", "update", "stop", "interrupt", "compact", "end"):
        cmd = prefix + ["event", scope, name]
        check('command = "' + " ".join(cmd) + '"' in config, "Missing handler")
        hooks[name] = cmd
    return server, hooks


def hook(root, hooks, name):
    envelope = {"hook_event_name": name, "prompt": MARKER, "transcript_path": MARKER,
                "last_assistant_message": MARKER, "session_id": MARKER, "tool_input": MARKER}
    result = json.loads(invoke(root, hooks[name], json.dumps(envelope).encode()))
    check("decision" not in result, "An extra turn was requested")
    return result


def agent(root, server, delta=None):
    messages = [
        {"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "fixture", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
        {"id": 3, "method": "tools/call", "params": {"name": "handoff_read", "arguments": {}}},
    ]
    if delta:
        messages.append({"id": 4, "method": "tools/call",
                         "params": {"name": "handoff_update", "arguments": delta}})
    wire = "".join(json.dumps(dict(row, jsonrpc="2.0")) + "\n" for row in messages).encode()
    replies = [json.loads(line) for line in invoke(root, server, wire).splitlines()]
    check([row["id"] for row in replies] == list(range(1, len(messages))), "Unexpected MCP replies")
    tools = replies[1]["result"]["tools"]
    check({tool["name"] for tool in tools} == {"handoff_read", "handoff_update"}, "Tool list")
    for reply in replies[2:]:
        check(not reply["result"]["isError"], "MCP tool rejected a valid update")
    if delta:
        check(json.loads(replies[3]["result"]["content"][0]["text"])["queued"], "Update missing")
    return json.loads(replies[2]["result"]["content"][0]["text"])


def main():
    check(shutil.which("context-handoff"), "Install this kit in a virtual environment first.")
    demo = json.loads((Path(__file__).parent / "demo/STATE.json").read_bytes())
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "örnek queue"
        root.mkdir()
        guidance = root / "AGENTS.md"
        guidance.write_bytes(b"Existing instructions\n")
        cli(root, "codex", "install", "--name", "Reading Queue", "--lang", "tr")
        check(not cli(root, "codex", "install")["changed"], "Setup not idempotent")
        server, hooks = commands(root)
        start = hook(root, hooks, "start")
        check("handoff_update" in start["hookSpecificOutput"]["additionalContext"], "No guidance")
        first = {k: demo[k] for k in ("project", "requirements", "status", "tasks", "next", "verification")}
        check(agent(root, server, first)["draft"] == "initial", "Unexpected draft")
        check(cli(root, "log") == [], "Server bypassed the checkpoint hook")
        hook(root, hooks, "update")
        check(cli(root, "validate")["revision"] == 1, "First checkpoint failed")
        print("PASS | Installed MCP server queued new facts. PostToolUse committed revision 1.")

        hook(root, hooks, "edit")
        decision = {"text": "Use ordered keys", "reason": "Preserve input order", "source": "Demo plan"}
        change = {"text": "Remove duplicates", "source": "main.py:8", "paths": ["main.py"],
                  "before": "Repeated slugs", "after": "Distinct slugs", "reason": "One line per slug"}
        next_step = {"text": "Rerun the queue check", "source": "Demo plan"}
        second = {"project": {"code_ref": "queue-v2"}, "changes": [change], "decisions": [decision],
                  "next": [next_step], "status": {"text": "Awaiting verification", "source": "Demo plan"}}
        agent(root, server, second)
        check(cli(root, "codex", "status")["queued"], "Missing staged update")
        # Deliberately omit PostToolUse. Simulate interruption, then a fresh client.
        hook(root, hooks, "interrupt")
        hook(root, hooks, "start")
        hook(root, hooks, "stop")
        brief = agent(root, server)
        check(brief["latest"]["revision"] == 2, "Interrupted handoff lost or duplicated")
        notes = brief["untrusted_notes"]
        check(decision in notes["decisions"] and next_step in notes["next"], "Missing new facts")
        check(demo["verification"][0] in notes["verification"], "Missing previous test evidence")
        check(len(cli(root, "search", "ordered keys")) == 1, "Search failed")
        check(not list((root / ".handoff").glob("*.zip")), "Unexpected export")
        for path in (root / ".handoff").rglob("*"):
            if path.is_file():
                check(MARKER.encode() not in path.read_bytes(), "Host input persisted")
        cli(root, "codex", "uninstall")
        check(guidance.read_bytes() == b"Existing instructions\n", "Instructions changed")
        check(cli(root, "validate")["revision"] == 2, "Uninstall damaged history")
        print("PASS | Interrupted update resumed once. New decision, next step and previous evidence intact.")
        print("Fixture uses actual installed commands. Host events and agent decisions are simulated.")


if __name__ == "__main__":
    main()
