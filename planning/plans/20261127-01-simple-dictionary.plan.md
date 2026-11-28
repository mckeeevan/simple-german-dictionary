# Simple German Dictionary — Implementation Plan

Details: [20261127-01-simple-dictionary-details.md](../details/20261127-01-simple-dictionary-details.md)  
Research: [20261127-01-simple-dictionary.md](../research/20261127-01-simple-dictionary.md)  
Prompt: [implement-simple-dictionary.prompt.md](../prompts/implement-simple-dictionary.prompt.md)

## Overview & Objectives

Build a layered German Simple Dictionary where ~420–450 high-frequency words are defined strictly using lower-layer words, grounded by ~50 multimodal Layer-0 seed words (emoji, SVG diagram, gesture, example), and served via a FastAPI API and learner-friendly web UI.

- **Phase isolation:** Every phase is independently committable with all tests passing and `coverage.json` emitted.
- **TDD discipline:** Code tasks follow RED (`NotImplementedError` stub + `xfail(strict=True)`) -> GREEN (implement, remove `xfail`) -> REFACTOR.

## Research Summary

| Area | Verified Decision | Research Ref |
| :--- | :--- | :--- |
| Frequency source | `wordfreq==3.1.1` offline export to `data/source_top500.json` + curation | [L16](../research/20261127-01-simple-dictionary.md#L16), [L28-L30](../research/20261127-01-simple-dictionary.md#L28-L30) |
| Storage & schema | `data/dictionary.yaml` + Pydantic `Entry` + frozen `DictionaryIndex` | [L32-L38](../research/20261127-01-simple-dictionary.md#L32-L38) |
| Matching & DAG | Explicit `forms` + regex tokenizer + `graphlib.TopologicalSorter` | [L23](../research/20261127-01-simple-dictionary.md#L23), [L40-L45](../research/20261127-01-simple-dictionary.md#L40-L45) |
| Web stack | FastAPI `0.165.0`, Pydantic `2.14.4`, Jinja2 `3.1.6`, Uvicorn `0.54.0` | [L18](../research/20261127-01-simple-dictionary.md#L18), [L48-L52](../research/20261127-01-simple-dictionary.md#L48-L52) |
| Testing & gates | `pytest.ini` (`coverage.json`), unit/API/UI/Playwright E2E, `doctor.py` | [L11-L14](../research/20261127-01-simple-dictionary.md#L11-L14), [L56-L60](../research/20261127-01-simple-dictionary.md#L56-L60) |

## Phased Checklist

### Phase 1: Core Packaging, Schema & Validator Engine (`t3a`–`t3c`)
Spec: [Details — Phase 1](../details/20261127-01-simple-dictionary-details.md#L14)

- [x] **Task 1.1:** Configure `pyproject.toml`, `pytest.ini` (`pythonpath = src`, `e2e` marker), `src/simple_dict/exceptions.py`, and verify `coverage.json` ([Details#L20](../details/20261127-01-simple-dictionary-details.md#L20))
- [x] **Task 1.2:** TDD `Entry`, `DictionaryIndex`, `load_entries`, and `build_index` + unit tests `test_models.py`, `test_loader.py` ([Details#L29](../details/20261127-01-simple-dictionary-details.md#L29))
- [x] **Task 1.3:** TDD German tokenizer & `[surface|lemma_id]` parser + `test_tokenizer.py` ([Details#L46](../details/20261127-01-simple-dictionary-details.md#L46))
- [x] **Task 1.4:** TDD inflection resolver, strict DAG `validate_dictionary`, `graph.py` closure/dependents + `test_validator.py`, `test_graph.py` ([Details#L57](../details/20261127-01-simple-dictionary-details.md#L57))
- [x] **Phase 1 Gate:** Full `pytest` passes, `coverage.json` includes `src/simple_dict`, `0` `xfail`/`skip` markers

### Phase 2: Core Word List Curation & Layer-0 Seeds (`t1a`–`t1c`, `t2a`–`t2b`)
Spec: [Details — Phase 2](../details/20261127-01-simple-dictionary-details.md#L75)

- [x] **Task 2.1:** Build `scripts/curate_wordlist.py` (and optional `scripts/suggest_forms.py`), export `data/source_top500.json`, curate `data/core_wordlist.yaml` (~420–450 lemmas) + `test_curation.py` ([Details#L82](../details/20261127-01-simple-dictionary-details.md#L82))
- [x] **Task 2.2:** Select ~50 Layer-0 seed words, author `static/diagrams/*.svg` & `data/dictionary.yaml` seeds + `test_dataset_integrity.py` ([Details#L93](../details/20261127-01-simple-dictionary-details.md#L93))
- [x] **Phase 2 Gate:** `pytest` passes (including `test_curation.py` and `test_dataset_integrity.py`) with 0 validator errors

### Phase 3: Layered German Definitions (`t4a`–`t4b`)
Spec: [Details — Phase 3](../details/20261127-01-simple-dictionary-details.md#L102)

- [x] **Task 3.1:** Author Layer 1 definitions in `data/dictionary.yaml` using only Layer-0 seeds and verify via `test_dataset_integrity.py` ([Details#L108](../details/20261127-01-simple-dictionary-details.md#L108))
- [x] **Task 3.2:** Author Layer 2+ definitions iteratively until 100% of `data/core_wordlist.yaml` is covered and enforce completeness in `test_dataset_integrity.py` ([Details#L115](../details/20261127-01-simple-dictionary-details.md#L115))
- [x] **Phase 3 Gate:** `pytest` passes with ~50 seeds, ~420–450 entries, 0 out-of-core/layer/cycle errors, and `coverage.json` updated

### Phase 4: FastAPI Backend, Learner UI, E2E & State Sync (`t5a`–`t5c`) — Skipped
Spec: [Details — Phase 4](../details/20261127-01-simple-dictionary-details.md#L127)

- [x] **Descoped (per user request):** FastAPI API & learner UI skipped; exported validated dictionary to `DICTIONARY.md` and `data/dictionary.json` via `scripts/export_dictionary.py` instead.

## Dependencies & State Mapping

| Phase | Depends On | `.claude-gui/state.yaml` Todos |
| :--- | :--- | :--- |
| Phase 1 | Repo baseline (`pytest.ini`, `setup/doctor.py`) | `t3a`, `t3b`, `t3c` |
| Phase 2 | Phase 1 (`models`, `loader`, `validator`) | `t1a`, `t1b`, `t1c`, `t2a`, `t2b` |
| Phase 3 | Phase 2 (`core_wordlist.yaml`, Layer-0 seeds) | `t4a`, `t4b`, `t4c` |
| Phase 4 | Skipped per user request (words & exports only) | — |

## Success Criteria

- [x] `pytest` passes across `tests/` and `tests/simple_dict/` with `coverage.json` emitted and `0` skipped/weakened tests.
- [x] `data/dictionary.yaml` contains ~50 Layer-0 seeds and ~420–450 total entries covering `data/core_wordlist.yaml`, with `0` out-of-core tokens, `0` same/upward-layer references, and `0` cycles, exported to `DICTIONARY.md` and `data/dictionary.json`.
- [x] `.claude-gui/state.yaml` (`structure`, `todos`, `updated`) is current and `python3 setup/doctor.py` exits `0`.
