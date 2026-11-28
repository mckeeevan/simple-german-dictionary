# Implement Simple German Dictionary

Execute the phased plan for the **Simple German Dictionary** one phase at a time with strict TDD and phase isolation.

## Context Files (Read First)

1. [Plan](../plans/20261127-01-simple-dictionary.plan.md)
2. [Details](../details/20261127-01-simple-dictionary-details.md)
3. [Research](../research/20261127-01-simple-dictionary.md)
4. `AGENTS.md`, `pytest.ini`, and `.claude-gui/state.yaml`

## Execution Rules

1. **One phase at a time:** Execute Phase 1 -> 2 -> 3 -> 4 in order. Stop after each phase and report changed files, test results, coverage status, and the next phase (unless explicitly asked to run multiple phases).
2. **TDD workflow (Python modules):**
   - **RED:** Create stubs raising `NotImplementedError`, write tests with real assertions marked `@pytest.mark.xfail(strict=True, reason=...)`, run `pytest` on the focused test file, and confirm expected failure (`xfailed`, not passing or erroring).
   - **GREEN:** Implement the minimum code to pass. Remove only the `xfail` marker from the test — never weaken assertions.
   - **REFACTOR:** Clean up edge cases and naming; re-run tests to keep green.
3. **Phase isolation:** Never introduce forward imports to a later phase. Never leave `xfail` or `skip` markers at a phase boundary. Update all callers and tests in the same phase when signatures change.
4. **Repo conventions:**
   - Python `3.13`: `from __future__ import annotations`, type annotations on public functions, `pathlib.Path` over string paths, specific exceptions, Pydantic/dataclass boundaries, tests under `tests/simple_dict/test_<module>.py`.
   - Never bypass checks (`# noqa`, `# type: ignore`, `@pytest.mark.skip`, weakening tests).
   - Consult `.gemini/config/plugins/modern-web-guidance-plugin/skills/modern-web-guidance/SKILL.md` before writing HTML/CSS/JS in Task 4.2.
   - Do not modify `pytest.ini` `addopts` (`--cov --cov-report=json:coverage.json`).
5. **Track progress on disk:**
   - Check off `- [x]` items in `planning/plans/20261127-01-simple-dictionary.plan.md` as each task finishes.
   - Record every file Added / Modified / Removed (and any plan deviation + reason) in `planning/changes/20261127-01-simple-dictionary-changes.md`.
   - Update `.claude-gui/state.yaml` (`todos` + `updated`) at phase boundaries as tasks complete.

## Step-by-Step Phase Summary

### Phase 1 — Core Packaging, Schema & Validator Engine (`t3a`–`t3c`)

- Configure `pyproject.toml` and `pytest.ini` (`pythonpath = src`, `e2e` marker, coverage `source`).
- Implement `exceptions.py`, `models.py`, `loader.py`, `tokenizer.py`, `validator.py`, and `graph.py` under `src/simple_dict/` via TDD (`tests/simple_dict/test_*.py`).
- **Boundary check:** Run `pytest`, verify `tests/test_doctor.py` and all Phase 1 tests pass, and confirm `coverage.json` covers `src/simple_dict`.

### Phase 2 — Core Word List Curation & Layer-0 Seeds (`t1a`–`t1c`, `t2a`–`t2b`)

- Build `scripts/curate_wordlist.py` (using `wordfreq`), export `data/source_top500.json`, and curate `data/core_wordlist.yaml` (~420–450 lemmas + `forms`) with `test_curation.py`.
- Author ~50 Layer-0 `seed` entries in `data/dictionary.yaml` and SVG diagrams in `static/diagrams/*.svg`, verified by `tests/simple_dict/test_dataset_integrity.py`.
- **Boundary check:** Run `pytest` and confirm 0 schema/validator errors.

### Phase 3 — Layered German Definitions (`t4a`–`t4b`)

- Author Layer 1 definitions (`t4a`) using only Layer-0 seeds; verify with `test_dataset_integrity.py`.
- Author Layer 2+ definitions (`t4b`) iteratively until 100% of `data/core_wordlist.yaml` is defined in `data/dictionary.yaml`; enforce full completeness, strict `< layer` DAG, and Layer-0 reachability in `test_dataset_integrity.py`.
- **Boundary check:** Run `pytest` and confirm 0 errors, 0 cycles, and updated `coverage.json`.

### Phase 4 — FastAPI Backend, Learner UI, E2E & State Sync (`t5a`–`t5c`)

- Implement `DictionaryService` (`src/simple_dict/service.py`) and JSON API (`src/simple_dict/app.py`) via TDD (`tests/simple_dict/test_api.py`).
- Consult `modern-web-guidance`, then build Jinja2 templates (`templates/*.html`), `static/styles.css`, `static/app.js`, and UI routes (`/`, `/seeds`, `/words/{id}`, `/layers/{n}`) via TDD (`tests/simple_dict/test_ui_routes.py`).
- Add Playwright E2E test `tests/e2e/test_learner_flow.py`.
- Update `.claude-gui/state.yaml` (`structure`, `todos` -> `done`, `session.phase: implemented`, fresh `updated` timestamp).
- **Final check:** Run `pytest` (all tests pass, `0` skipped, `coverage.json` generated) and `python3 setup/doctor.py` (must exit `0`).

## Completion

When all checkboxes in `planning/plans/20261127-01-simple-dictionary.plan.md` are `[x]`, finalize the release summary in `planning/changes/20261127-01-simple-dictionary-changes.md`, confirm `python3 setup/doctor.py` exits `0`, and hand off to `verify-code` without committing.
