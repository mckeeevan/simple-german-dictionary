# Simple German Dictionary — Changes Record

## Antigravity Hook Activation

- **Added** `hooks/antigravity_gui_hook.py`: Fail-open Work View event emitter for Antigravity (`PostToolUse`, `PreInvocation`, `Stop`).
- **Added** `.agents/hooks.json`: Lifecycle hook registration emitted by `sync/sync.py`.
- **Added** `tests/test_antigravity_hook.py`: Unit tests for Antigravity hook event mapping, redaction, prompt dedup, and fail-open behavior.
- **Added** `docs/BOOTSTRAP-KIT-ANTIGRAVITY-IMPROVEMENTS.md`: Guide for upstreaming Antigravity live hook support into `bootstrap-kit`.
- **Modified** `sync/sync.py`: Registered `antigravity` in `EMITTER_TOOLS` and emitted `.agents/hooks.json` in `emit_antigravity()`.
- **Modified** `tests/test_sync.py`: Updated read-only emitter assertions for Antigravity hook emission.

## Phase 1: Core Packaging, Schema & Validator Engine (`t3a`–`t3c`)

### Task 1.1 — Packaging, Coverage & Exception Hierarchy
- **Modified** `.gitignore`: Ignored `.venv/`.
- **Modified** `pytest.ini`: Added `pythonpath = src` and registered the `e2e` marker while preserving `coverage.json` output.
- **Added** `pyproject.toml`: Configured Python 3.13 package metadata, runtime/dev/curation dependencies, and coverage source paths. *Deviation from details:* used compatible `>=` dependency bounds instead of strict `==` pins for cleaner resolver compatibility; `setuptools>=68` added as build backend.
- **Added** `src/simple_dict/__init__.py`: Initialized `simple_dict` package.
- **Added** `src/simple_dict/exceptions.py`: Defined `DictionaryError`, `SchemaValidationError`, `OutOfCoreTokenError`, `LayerViolationError`, `CycleError`, and `EntryNotFoundError`.
- **Added** `tests/simple_dict/__init__.py`: Initialized `simple_dict` test package.

### Task 1.2 — Entry Schema & YAML Loader (`t3a`)
- **Removed** `tests/simple_dict/__init__.py`: *Deviation from details:* removed colliding test-package `__init__.py` so pytest resolves `simple_dict` unambiguously to `src/simple_dict/`.
- **Added** `src/simple_dict/models.py`: Implemented `PartOfSpeech`, frozen `Entry` with seed/defined/diagram/forms validators, and `DictionaryIndex`.
- **Added** `src/simple_dict/loader.py`: Implemented `load_entries` (wrapping YAML/validation errors in `SchemaValidationError`) and `build_index` (rejecting duplicate IDs).
- **Added** `tests/simple_dict/test_models.py`, `tests/simple_dict/test_loader.py`: Unit tests covering valid/invalid seeds, defined entries, YAML parsing, and index building.

### Task 1.3 — German Tokenizer & Disambiguation Tag Parser (`t3b`)
- **Added** `src/simple_dict/tokenizer.py`: Implemented `Token`, `tokenize` (supporting German umlauts, `ß`, hyphenated compounds, and `[surface|lemma_id]` tags while rejecting bare digits and malformed brackets), and `extract_word_tokens`.
- **Added** `tests/simple_dict/test_tokenizer.py`: Unit tests covering span preservation, hyphenation, disambiguation tags, bare-digit rejection, and malformed bracket errors.

### Task 1.4 — Inflection Matcher, Strict DAG Validator & Graph (`t3b`, `t3c`)
- **Added** `src/simple_dict/validator.py`: Implemented `resolve_token`, `resolve_text_dependencies`, `check_acyclic` (via `graphlib.TopologicalSorter`), `ValidationReport`, and `validate_dictionary`.
- **Added** `src/simple_dict/graph.py`: Implemented `GraphResult`, `build_dependency_graph`, `dependents_of`, and `prerequisite_closure`.
- **Added** `tests/simple_dict/test_validator.py`, `tests/simple_dict/test_graph.py`: Unit tests for multi-layer DAGs, out-of-core rejection, same/upward-layer rejection, homograph disambiguation, SVG existence checks, `CycleError` (self/2-node/3-node), and Layer-0 prerequisite closures.

## Phase 2: Core Word List Curation & Layer-0 Seeds (`t1a`–`t1c`, `t2a`–`t2b`)

### Task 2.1 — Frequency Extraction & Core Word List Curation (`t1a`–`t1c`)
- **Added** `scripts/curate_wordlist.py`: Implemented `filter_raw_tokens`, `load_wordlist`, and `export_top500` using `wordfreq`.
- **Added** `scripts/suggest_forms.py`: Optional `simplemma` authoring helper for grouping surface tokens.
- **Added** `data/source_top500.json`: Exported top 500 German frequency tokens and Zipf scores.
- **Added** `data/core_wordlist.yaml`: Curated core German word list (434 lemmas with merged inflections, restored noun capitalization/`ß`, and essential defining words).
- **Added** `tests/simple_dict/test_curation.py`: Unit and data tests verifying noise filtering, top-500 export, and core word list bounds/schema.

### Task 2.2 — Layer-0 Seed Selection, SVG Diagrams & Seed Integrity (`t2a`–`t2b`)
- **Added** `data/dictionary.yaml`: Authored 52 foundational Layer-0 `seed` entries aligned with `data/core_wordlist.yaml`, each with a simple German example and emoji/gesture/diagram anchors.
- **Added** `static/diagrams/*.svg` (12 files): Created SVG illustrations for `in`, `auf`, `an`, `mit`, `von`, `zu`, `Haus`, `Wasser`, `Hand`, `Auge`, `Sonne`, and `Baum`.
- **Added** `tests/simple_dict/test_dataset_integrity.py`: Verified seed count (`45 <= seeds <= 55`), alignment with `data/core_wordlist.yaml`, and full `validate_dictionary(..., static_dir=Path("static"))`.

## Phase 3: Layered German Definitions (`t4a`–`t4b`)

### Task 3.1 — Author Layer 1 Definitions (`t4a`)
- **Modified** `data/dictionary.yaml`: Added 165 Layer-1 `defined` entries (total 217 entries) using strictly the 52 Layer-0 seed words.
- **Modified** `tests/simple_dict/test_dataset_integrity.py`: Added Layer-1 existence check alongside full `validate_dictionary` verification.

### Task 3.2 — Author Layer 2+ Definitions & Full Completeness Gate (`t4b`)
- **Modified** `data/dictionary.yaml`: Authored remaining 221 entries across Layers 2–4 (Layer 0: 52, Layer 1: 165, Layer 2: 126, Layer 3: 79, Layer 4: 16; 438/438 total), including the user's exact `schön`, `Arbeit`, and `Gefühl` definitions.
- **Modified** `tests/simple_dict/test_dataset_integrity.py`: Enforced 100% `core_wordlist.yaml` coverage, `420 <= entry_count <= 450`, strict DAG acyclicity, and Layer-0 prerequisite reachability for every defined entry.

## Export & Scope Wrap-Up
- **Added** `scripts/export_dictionary.py`: Exports validated `data/dictionary.yaml` to readable `DICTIONARY.md` and structured `data/dictionary.json`.
- **Added** `DICTIONARY.md`, `data/dictionary.json`: Exported 438-entry Simple German Dictionary (Layers 0–4).
- **Added** `tests/simple_dict/test_export.py`: Verifies Markdown/JSON rendering and exported file parity with `data/dictionary.yaml`.
- **Modified** `pyproject.toml`: Dropped unused `fastapi`, `uvicorn`, `jinja2`, and `httpx` dependencies after descoping Phase 4 web UI per user request.
- **Modified** `planning/plans/20261127-01-simple-dictionary.plan.md`: Marked Phase 4 skipped (words & exports only) and checked off completion criteria.
