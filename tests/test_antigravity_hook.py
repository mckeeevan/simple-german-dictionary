"""Tests for hooks/antigravity_gui_hook.py — live Work View emitter."""
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
import antigravity_gui_hook  # noqa: E402


def read_events(gui: Path) -> list[dict]:
    p = gui / "events.jsonl"
    if not p.is_file():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def test_post_tool_use_read_edit_and_state(tmp_path):
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "conversationId": "conv-1",
        "toolCall": {"name": "read_file", "args": {"Path": str(tmp_path / "src" / "a.py")}},
    })
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "edit_file", "args": {"Path": str(tmp_path / "src" / "a.py")}},
    })
    # Reading .claude-gui/state.yaml is dropped; writing it emits type=state.
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "read_file", "args": {"Path": str(tmp_path / ".claude-gui" / "state.yaml")}},
    })
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "write_file", "args": {"Path": str(tmp_path / ".claude-gui" / "state.yaml")}},
    })

    evs = read_events(tmp_path / ".claude-gui")
    assert [(e["type"], e["target"]) for e in evs] == [
        ("read", "src/a.py"),
        ("edit", "src/a.py"),
        ("state", ".claude-gui/state.yaml"),
    ]
    assert evs[0]["session"] == "conv-1"
    assert evs[0]["auto"] is True
    assert (tmp_path / ".claude-gui" / "heartbeat").is_file()


def test_post_tool_use_run_inspect_test_and_redaction(tmp_path):
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "ls -la && git status"}},
    })
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "curl -H 'Authorization: Bearer secret12345' https://example.com"}},
    })
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "python3 -m pytest -q"}},
    })
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "error": "exit status 1",
        "toolCall": {"name": "run_command", "args": {"CommandLine": "pytest tests/test_x.py"}},
    })

    evs = read_events(tmp_path / ".claude-gui")
    assert len(evs) == 3
    assert evs[0]["type"] == "run"
    assert "secret12345" not in evs[0]["target"]
    assert "Bearer <redacted>" in evs[0]["target"]
    assert evs[1]["type"] == "test"
    assert evs[1]["ok"] is True
    assert evs[2]["type"] == "test"
    assert evs[2]["ok"] is False


def test_subagent_prompt_dedup_and_stop(tmp_path):
    antigravity_gui_hook.handle({
        "hookEventName": "PreInvocation",
        "cwd": str(tmp_path),
        "lastUserInput": "Build the dictionary",
    })
    # Second PreInvocation in same turn with identical lastUserInput is deduped.
    antigravity_gui_hook.handle({
        "hookEventName": "PreInvocation",
        "cwd": str(tmp_path),
        "lastUserInput": "Build the dictionary",
    })
    antigravity_gui_hook.handle({
        "hookEventName": "PostToolUse",
        "cwd": str(tmp_path),
        "toolCall": {"name": "invoke_subagent", "args": {"Role": "Dictionary Researcher"}},
    })
    antigravity_gui_hook.handle({
        "hookEventName": "Stop",
        "cwd": str(tmp_path),
        "terminationReason": "NO_TOOL_CALL",
    })

    evs = read_events(tmp_path / ".claude-gui")
    assert [(e["agent"], e["type"], e["target"]) for e in evs] == [
        ("user", "prompt", "Build the dictionary"),
        ("main", "spawn", "Dictionary Researcher"),
        ("main", "stop", "NO_TOOL_CALL"),
    ]


def test_main_fail_open_prints_empty_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ANTIGRAVITY_GUI_CWD", str(tmp_path))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{not-valid-json"))
    rc = antigravity_gui_hook.main()
    assert rc == 0
    assert capsys.readouterr().out.strip() == "{}"
