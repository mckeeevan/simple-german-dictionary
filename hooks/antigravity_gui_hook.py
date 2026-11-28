#!/usr/bin/env python3
"""antigravity_gui_hook.py — automatic events.jsonl emitter for Antigravity.

Wired via .agents/hooks.json (PostToolUse, PreInvocation, Stop). Reads the
camelCase hook JSON payload from stdin, appends a mapped event line to
<root>/.claude-gui/events.jsonl, updates <root>/.claude-gui/heartbeat, and
prints `{}` to stdout.

Design rules (matching claude_gui_hook.py and copilot_gui_hook.py):
  * Fail-open: any error is swallowed, prints `{}`, and exits 0.
  * Writes only to .claude-gui/ — never touches source files.
  * Secrets in commands and prompts are redacted at write time.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_BYTES = 200_000
KEEP = 400
MAX_TEXT = 160

READ_TOOLS = {"read_file"}
EDIT_TOOLS = {"edit_file", "write_file"}

TEST_RE = re.compile(
    r"(^|[\s;&|(])(npm|pnpm|yarn|bun)\s+(run\s+)?test\b"
    r"|\b(pytest|jest|vitest|mocha|rspec|phpunit|ctest|tox|nox)\b"
    r"|\b(cargo|go|dotnet|mix|swift|deno)\s+test\b"
    r"|\bnode\s+--test\b"
    r"|\bpython3?\s+-m\s+(pytest|unittest)\b"
    r"|\bmake\s+(test|check)\b"
)

INSPECT_RE = re.compile(
    r"^\s*(ls|ll|pwd|cat|head|tail|less|more|file|stat|wc|which|echo|printf|sleep|"
    r"grep|rg|find|tree|du|df|ps|top|env|printenv|date|uname|whoami|hostname|"
    r"git\s+(status|log|diff|show|branch|remote|ls-files|rev-parse|describe))"
)

CD_PREFIX_RE = re.compile(r"^\s*cd\s+\S+\s*(?:&&|;)\s*")

REDACTIONS = [
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9\-_\.=+/]{8,}"), "Bearer <redacted>"),
    (re.compile(r"(?i)\b(token|api[_-]?key|secret|password|passwd|auth)\b\s*[=:]\s*\S+"), r"\1=<redacted>"),
    (re.compile(r"\b[A-Za-z0-9+.\-]+://[^/\s:@]+:[^/\s@]+@"), "<scheme>://<redacted>@"),
    (re.compile(r"\b[A-Za-z0-9+/]{40,}={0,2}\b"), "<redacted-base64>"),
]


def redact(text: str) -> str:
    for rx, sub in REDACTIONS:
        text = rx.sub(sub, text)
    return text


def short(s: object, n: int = MAX_TEXT) -> str:
    text = " ".join(str(s or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def resolve_root(data: dict) -> Path:
    env_cwd = os.environ.get("ANTIGRAVITY_GUI_CWD")
    if env_cwd:
        return Path(env_cwd).resolve()
    if data.get("cwd"):
        return Path(str(data["cwd"])).resolve()
    ws = data.get("workspacePaths") or []
    if isinstance(ws, list) and ws:
        return Path(str(ws[0])).resolve()
    return Path(__file__).resolve().parent.parent


def rel(path: str | None, root: Path) -> str | None:
    if not path:
        return None
    try:
        target = Path(path).resolve()
        if target.is_relative_to(root):
            return str(target.relative_to(root))
        return os.path.join("..", target.name)
    except (OSError, ValueError):
        return Path(path).name


def in_state_dir(path: str | None, root: Path) -> bool:
    if not path:
        return False
    try:
        target = Path(path)
        if not target.is_absolute():
            target = root / target
        return target.resolve().is_relative_to((root / ".claude-gui").resolve())
    except (OSError, ValueError):
        return False


def is_inspect(cmd: str) -> bool:
    if not cmd or "gui_tailer" in cmd:
        return True
    for seg in re.split(r"&&|;", cmd):
        seg = CD_PREFIX_RE.sub("", seg).strip()
        if not seg or re.match(r"^cd\s+\S+\s*$", seg):
            continue
        if not INSPECT_RE.search(seg):
            return False
    return True


def is_test_command(cmd: str) -> bool:
    return bool(TEST_RE.search(cmd or ""))


def _is_duplicate_prompt(gui: Path, prompt: str) -> bool:
    """Avoid logging the same user prompt on every PreInvocation inside one turn."""
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
    marker = gui / ".last_ag_prompt"
    try:
        if marker.is_file() and marker.read_text(encoding="utf-8").strip() == digest:
            return True
        gui.mkdir(parents=True, exist_ok=True)
        marker.write_text(digest, encoding="utf-8")
    except OSError:
        return False
    return False


def append_event(gui: Path, ev: dict) -> None:
    gui.mkdir(parents=True, exist_ok=True)
    events = gui / "events.jsonl"
    with events.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ev, separators=(",", ":")) + "\n")
    if events.stat().st_size > MAX_BYTES:
        lines = events.read_text(encoding="utf-8").splitlines()
        hist = gui / "history"
        hist.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        (hist / f"events-{stamp}.jsonl").write_text(
            "\n".join(lines[:-KEEP]) + "\n", encoding="utf-8"
        )
        events.write_text("\n".join(lines[-KEEP:]) + "\n", encoding="utf-8")
    (gui / "heartbeat").write_text(now_iso(), encoding="utf-8")


def to_event(data: dict, root: Path) -> dict | None:
    event_name = data.get("hookEventName")

    if event_name == "PreInvocation":
        prompt = str(data.get("lastUserInput") or "").strip()
        if not prompt:
            return None
        if _is_duplicate_prompt(root / ".claude-gui", prompt):
            return None
        return {"agent": "user", "type": "prompt", "target": short(redact(prompt))}

    if event_name == "Stop":
        reason = data.get("terminationReason") or "turn finished"
        return {"agent": "main", "type": "stop", "target": short(reason, 80)}

    if event_name != "PostToolUse":
        return None

    tool_call = data.get("toolCall") or {}
    tool = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        args = {}

    if tool in READ_TOOLS or tool in EDIT_TOOLS:
        path = args.get("Path") or args.get("path")
        target = rel(path, root)
        if in_state_dir(path, root):
            if tool in READ_TOOLS:
                return None
            return {"agent": "main", "type": "state", "target": target}
        return {
            "agent": "main",
            "type": "edit" if tool in EDIT_TOOLS else "read",
            "target": target,
        }

    if tool == "run_command":
        cmd = str(args.get("CommandLine") or "")
        if "events.jsonl" in cmd or "tools/gui.py" in cmd or is_inspect(cmd):
            return None
        cleaned = redact(short(cmd, 80))
        if is_test_command(cmd):
            return {
                "agent": "main",
                "type": "test",
                "target": cleaned,
                "ok": not bool(data.get("error")),
            }
        ev: dict = {"agent": "main", "type": "run", "target": cleaned}
        if data.get("error"):
            ev["ok"] = False
        return ev

    if tool == "invoke_subagent":
        target = args.get("Role") or args.get("TypeName") or "subagent"
        return {"agent": "main", "type": "spawn", "target": short(target, 80)}

    if tool == "send_message":
        recipient = args.get("Recipient") or "agent"
        return {"agent": "main", "type": "message", "target": short(recipient, 80)}

    if tool == "search_web":
        query = args.get("query") or ""
        return {"agent": "main", "type": "search", "target": short(query, 80)}

    return None


def handle(data: dict) -> None:
    root = resolve_root(data)
    ev = to_event(data, root)
    if ev is None:
        return
    full = {"t": now_iso(), "auto": True, **ev}
    if data.get("conversationId"):
        full["session"] = str(data["conversationId"])
    append_event(root / ".claude-gui", full)


def main() -> int:
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        if isinstance(data, dict):
            handle(data)
    except Exception:  # noqa: BLE001 — fail-open hook contract
        pass
    print("{}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
