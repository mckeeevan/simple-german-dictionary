# Making `bootstrap-kit` Support Antigravity Work View Live Out of the Box

Antigravity supports native lifecycle hooks via `.agents/hooks.json`
(`PostToolUse`, `PreInvocation`, `Stop`, `SessionStart`). Currently,
`bootstrap-kit` treats Antigravity as hookless and degrades the Work View to
read-only. This guide lists the exact changes needed in `bootstrap-kit` so
freshly bootstrapped projects stream live Work View events automatically.

## Current Gaps Observed

| Area | Current Behavior | Impact |
| :--- | :--- | :--- |
| `sync/sync.py` (`EMITTER_TOOLS`) | Lists only `claude` and `copilot`. | Prints `degrade: antigravity has no events.jsonl emitter`; no hook file is created. |
| `sync/sync.py` (`emit_antigravity`) | Writes `GEMINI.md` and warns that subagents degrade. | Never emits `.agents/hooks.json` (and misstates subagent support). |
| `hooks/` | Has `claude_gui_hook.py` and `copilot_gui_hook.py`. | Missing `antigravity_gui_hook.py` for camelCase Antigravity hook payloads. |
| `setup/bootstrap.py` / viewer launch | Assumes default port `8765` is free. | Fails with `OSError: [Errno 48]` when another project occupies `8765`. |
| `docs/OPEN-QUESTIONS.md` | Tracks Qwen/Copilot/Antigravity capabilities. | Omits Antigravity `.agents/hooks.json` and `invoke_subagent` support. |

## Required Changes in `bootstrap-kit`

### 1. Add `hooks/antigravity_gui_hook.py`

Create a fail-open emitter matching `hooks/claude_gui_hook.py` and
`hooks/copilot_gui_hook.py`:

- Read camelCase JSON from `stdin` (`hookEventName`, `toolCall.name`,
  `toolCall.args`, `cwd`, `workspacePaths`, `lastUserInput`,
  `terminationReason`, `error`, `conversationId`).
- Resolve project root via `ANTIGRAVITY_GUI_CWD`, `cwd`, `workspacePaths[0]`,
  or `Path(__file__).resolve().parent.parent`.
- Map `PostToolUse` tools (`read_file` -> `read`, `edit_file`/`write_file` ->
  `edit` or `state`, `run_command` -> `run` or `test` while dropping
  `INSPECT_RE` noise, `invoke_subagent` -> `spawn`, `send_message` ->
  `message`, `search_web` -> `search`).
- Map `PreInvocation` (`lastUserInput`) -> `prompt` (deduplicated per turn via
  a digest marker in `.claude-gui/` so multi-step turns log one prompt) and
  `Stop` -> `stop`.
- Redact secrets (`Bearer`, tokens, passwords, URL credentials, base64 blobs).
- Always print `{}` to `stdout` and exit `0` so the hook never blocks a turn.

### 2. Wire `.agents/hooks.json` in `sync/sync.py`

Update `sync/sync.py` so `antigravity` is treated as a first-class emitter:

```python
EMITTER_TOOLS = {
    "claude": "hooks/claude_gui_hook.py",
    "copilot": "hooks/copilot_gui_hook.py",
    "antigravity": "hooks/antigravity_gui_hook.py",
}
```

In `emit_antigravity()`, generate `.agents/hooks.json` (and add it to
`written` so `sync/manifest.json` tracks drift):

```json
{
  "antigravity-gui": {
    "PostToolUse": [
      {
        "matcher": "*",
        "hooks": [
          {
            "type": "command",
            "command": "python3 ../hooks/antigravity_gui_hook.py",
            "timeout": 10
          }
        ]
      }
    ],
    "PreInvocation": [
      {
        "type": "command",
        "command": "python3 ../hooks/antigravity_gui_hook.py",
        "timeout": 10
      }
    ],
    "Stop": [
      {
        "type": "command",
        "command": "python3 ../hooks/antigravity_gui_hook.py",
        "timeout": 10
      }
    ]
  }
}
```

Use `../hooks/antigravity_gui_hook.py` because Antigravity executes command
hooks with the working directory set to the folder containing `hooks.json`
(`.agents/`).

### 3. Validate in `sync/lint.py` and `setup/doctor.py`

- In `sync/lint.py`: when `antigravity` is in `profile.tools`, verify
  `.agents/hooks.json` is valid JSON and its command targets exist.
- In `setup/doctor.py`: check that `hooks/antigravity_gui_hook.py` and
  `.agents/hooks.json` exist when `antigravity` is enabled.

### 4. Auto-Select a Free Viewer Port

Update `BOOTSTRAP.md` / `setup/bootstrap.py` (or a small launcher helper in
`tools/`) to pick the next free port starting at `8765` instead of failing on
`OSError: [Errno 48] Address already in use` when multiple projects run
`claude-gui` concurrently.

### 5. Keep `state.yaml` Fresh via `Stop` or `PostToolUse` Guard

`setup/doctor.py` fails check #7 when `events.jsonl` is more than 15 minutes
newer than `state.yaml`'s `updated` timestamp. Add an optional Antigravity
`Stop` hook check (matching `tools/workview_guard.py` when `.claude-gui/guard.yaml`
has `enabled: true`) that reminds the agent to refresh `todos` and `updated`
whenever live events outpace `state.yaml`.

### 6. Update Documentation and Tests

- Update `docs/OPEN-QUESTIONS.md` to record Antigravity's `.agents/hooks.json`
  support and `invoke_subagent` capability.
- Add `tests/test_antigravity_hook.py` (covering `read_file`, `edit_file`,
  `run_command` test/inspect/redaction, `PreInvocation` dedup, `Stop`, and
  fail-open stdin errors) and extend `tests/test_sync.py` and
  `tests/test_lint.py` to assert `.agents/hooks.json` emission and validation.
