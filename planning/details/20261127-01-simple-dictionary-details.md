# Simple German Dictionary — Implementation Details

Plan: [20261127-01-simple-dictionary.plan.md](../plans/20261127-01-simple-dictionary.plan.md)  
Research: [20261127-01-simple-dictionary.md](../research/20261127-01-simple-dictionary.md)  
Runtime: Python `3.13.5` ([research:L4](../research/20261127-01-simple-dictionary.md#L4))

## Global Rules & Constraints

- **Phase isolation:** Every phase must leave all tests passing and `coverage.json` generated. No forward imports; signature changes update all callers and tests in the same phase.
- **TDD cycle:** Testable Python tasks follow RED (`NotImplementedError` stub + `@pytest.mark.xfail(strict=True)` test with real assertions) -> GREEN (implement, remove `xfail` marker only) -> REFACTOR. Zero `xfail` or `skip` markers may remain at a task/phase boundary.
- **Conventions (`stacks/python-fastapi/rules/python.md`):** `from __future__ import annotations`, full public type annotations, `pathlib.Path` over string paths, specific exceptions with messages, Pydantic/dataclass models across boundaries, tests under `tests/` mirroring `src/`.
- **Note on module layout:** Research mentions `services/` in §3.3 ([research:L40-L41](../research/20261127-01-simple-dictionary.md#L40-L41)) and `src/simple_dict/` in §3.4 ([research:L49](../research/20261127-01-simple-dictionary.md#L49)); use `src/simple_dict/` consistently and isolate HTTP routes (`app.py`) from lookup logic (`service.py`) per [research:L13](../research/20261127-01-simple-dictionary.md#L13).

## Phase 1: Core Packaging, Schema & Validator Engine (`t3a`–`t3c`)

- **Dependencies:** Existing repo (`pytest.ini`, `setup/doctor.py`, `tests/test_doctor.py`).
- **Research links:** [research:L11-L24](../research/20261127-01-simple-dictionary.md#L11-L24), [research:L32-L46](../research/20261127-01-simple-dictionary.md#L32-L46), [research:L58](../research/20261127-01-simple-dictionary.md#L58).
- **Phase success criteria:** `pytest` passes (`tests/test_doctor.py` + `tests/simple_dict/test_*.py`), `coverage.json` includes `src/simple_dict`, 0 `xfail`/`skip` markers.

### Task 1.1: Packaging, Coverage & Exception Hierarchy

- **Files:**
  - Modify `pytest.ini`: preserve `addopts = --cov --cov-report=json:coverage.json` ([research:L11](../research/20261127-01-simple-dictionary.md#L11)); add `pythonpath = src` and register `markers = e2e: End-to-end browser tests`. (Do not duplicate `addopts` in `pyproject.toml`, because `pytest.ini` takes precedence.)
  - Create `pyproject.toml`: `requires-python = ">=3.13"`; runtime deps `fastapi==0.165.0`, `pydantic==2.14.4`, `uvicorn==0.54.0`, `jinja2==3.1.6`, `pyyaml>=6.0.2` ([research:L18](../research/20261127-01-simple-dictionary.md#L18), [research:L48](../research/20261127-01-simple-dictionary.md#L48)); optional `[curation]` (`wordfreq==3.1.1`, `simplemma==2.0.0`); optional `[dev]` (`pytest==9.2.0`, `pytest-cov==7.1.0`, `httpx==0.28.1`, `pytest-playwright`); `[tool.coverage.run]` `source = ["setup", "sync", "src/simple_dict"]`, `omit = ["tests/*"]`.
  - Create `src/simple_dict/__init__.py` and `src/simple_dict/exceptions.py`: `DictionaryError(Exception)`, `SchemaValidationError`, `OutOfCoreTokenError`, `LayerViolationError`, `CycleError`, `EntryNotFoundError`.
  - Create `tests/simple_dict/__init__.py`.
- **Verification:** Install editable env (`pip install -e ".[dev]"`), run `pytest`, confirm `tests/test_doctor.py` passes and `coverage.json` lists `src/simple_dict`.

### Task 1.2: Entry Schema & YAML Loader (`t3a`)

- **Files:** `src/simple_dict/models.py`, `src/simple_dict/loader.py`, `tests/simple_dict/test_models.py`, `tests/simple_dict/test_loader.py`.
- **Spec (`models.py`):** ([research:L32-L37](../research/20261127-01-simple-dictionary.md#L32-L37))
  - `PartOfSpeech = Literal["noun","verb","adj","adv","prep","conj","pron","det","part","num"]`
  - `Entry(BaseModel)` (`frozen=True`): `id: str`, `lemma: str`, `pos: PartOfSpeech`, `layer: int` (`Field(ge=0)`), `kind: Literal["seed","defined"]`, `forms: list[str]` (non-empty, must include `lemma`), `freq_rank: int | None = None`, `definition: str | None = None`, `example: str | None = None`, `emoji: str | None = None`, `diagram: str | None = None`, `gesture: str | None = None`.
  - Model validators:
    - `kind == "seed"` -> `layer == 0`, `definition is None`, non-empty `example`, at least one of `(emoji, diagram, gesture)` non-empty; if `diagram` is set, must be relative `diagrams/<name>.svg`.
    - `kind == "defined"` -> `layer >= 1`, non-empty `definition`.
  - `DictionaryIndex` (`@dataclass(frozen=True)`): `entries_by_id: dict[str, Entry]`, `surface_to_lemmas: dict[str, frozenset[str]]`, `layers: dict[int, tuple[Entry, ...]]`.
- **Spec (`loader.py`):**
  - `load_entries(path: Path) -> list[Entry]`: parses YAML list under top-level `entries` (or root list), wraps `yaml.YAMLError` / Pydantic `ValidationError` into `SchemaValidationError`.
  - `build_index(entries: Sequence[Entry]) -> DictionaryIndex`: builds lookup maps; raises `SchemaValidationError` on duplicate `entry.id`.
- **TDD:**
  - RED: Stub `Entry` validators, `load_entries`, `build_index`; write `test_models.py` & `test_loader.py` (`xfail(strict=True)`) testing valid seed/defined entries, seed missing media/example or setting `definition`, defined at `layer=0` or blank `definition`, `forms` missing `lemma`, duplicate IDs, malformed YAML.
  - GREEN / REFACTOR: Implement models & loader; remove `xfail`; run `pytest tests/simple_dict/test_models.py tests/simple_dict/test_loader.py`.

### Task 1.3: German Tokenizer & Disambiguation Tag Parser (`t3b`)

- **Files:** `src/simple_dict/tokenizer.py`, `tests/simple_dict/test_tokenizer.py`.
- **Spec:** ([research:L23](../research/20261127-01-simple-dictionary.md#L23), [research:L40](../research/20261127-01-simple-dictionary.md#L40))
  - `Token` (`@dataclass(frozen=True)`): `surface: str`, `explicit_lemma_id: str | None`, `start: int`, `end: int`, `is_word: bool`.
  - `tokenize(text: str) -> list[Token]`: scans `text` left-to-right preserving non-word spans (`is_word=False`) for UI rendering, recognizing `[surface|lemma_id]` disambiguation tags and German word tokens `[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)?`. Raises `SchemaValidationError` on bare digits (`\d+`) or malformed `[...]` brackets.
  - `extract_word_tokens(text: str) -> list[Token]`: filters `is_word=True`.
- **TDD:**
  - RED: Stub `tokenize` & `extract_word_tokens`; write `test_tokenizer.py` (`xfail(strict=True)`) covering umlauts (`ÄÖÜäöü`), `ß`, hyphens (`E-Mail` / `hin-und-her`), punctuation boundaries, `[sein|sein_verb]` inline tag, bare digits, and malformed `[broken|` tag.
  - GREEN / REFACTOR: Implement regex scanner; remove `xfail`; run `pytest tests/simple_dict/test_tokenizer.py`.

### Task 1.4: Inflection Matcher, Strict DAG Validator & Graph (`t3b`, `t3c`)

- **Files:** `src/simple_dict/validator.py`, `src/simple_dict/graph.py`, `tests/simple_dict/test_validator.py`, `tests/simple_dict/test_graph.py`.
- **Spec (`validator.py`):** ([research:L41-L45](../research/20261127-01-simple-dictionary.md#L41-L45))
  - `resolve_token(token: Token, index: DictionaryIndex) -> frozenset[str]`: if `explicit_lemma_id` is set, return `{explicit_lemma_id}` if present in `entries_by_id` else empty set; otherwise return `index.surface_to_lemmas.get(token.surface.lower(), frozenset())`.
  - `ValidationReport` (`@dataclass(frozen=True)`): `entry_count: int`, `seed_count: int`, `max_layer: int`, `dependencies: dict[str, frozenset[str]]`.
  - `validate_dictionary(entries: Sequence[Entry], *, check_examples: bool = False, static_dir: Path | None = None) -> ValidationReport`:
    1. Build `DictionaryIndex`.
    2. For every `layer >= 1` entry, tokenize `definition` (and `example` if `check_examples`). For each word token: empty resolution raises `OutOfCoreTokenError`; non-empty resolution with zero candidates having `candidate.layer < entry.layer` raises `LayerViolationError`.
    3. Record resolved lower-layer edges `{entry.id: deps}` and run `graphlib.TopologicalSorter(edges).prepare()`, translating `graphlib.CycleError` into `simple_dict.exceptions.CycleError`.
    4. When `static_dir` is given, verify `(static_dir / entry.diagram).is_file()` for every entry with `diagram is not None`.
- **Spec (`graph.py`):**
  - `GraphResult` (`@dataclass(frozen=True)`): `root_id: str`, `prerequisites: dict[str, tuple[str, ...]]`, `layers: dict[int, tuple[Entry, ...]]`, `dependents: tuple[Entry, ...]`.
  - `build_dependency_graph(index: DictionaryIndex) -> dict[str, frozenset[str]]`, `prerequisite_closure(entry_id: str, index: DictionaryIndex) -> GraphResult`, `dependents_of(entry_id: str, index: DictionaryIndex) -> tuple[Entry, ...]`. Raise `EntryNotFoundError` for unknown ID.
- **TDD:**
  - RED: Stub `resolve_token`, `validate_dictionary`, `prerequisite_closure`, `dependents_of`; write `test_validator.py` & `test_graph.py` (`xfail(strict=True)`) testing valid multi-layer DAG, self-cycle, 2-node/3-node `CycleError` (constructed via `edges` / mocked layer bypass to prove `TopologicalSorter` guard independently), same-layer & upward-layer rejection, out-of-core rejection, inflected form matching, homograph disambiguation (`sein` verb vs det), missing diagram file, and closure reaching Layer 0.
  - GREEN / REFACTOR: Implement validator & graph; remove `xfail`; run full `pytest`.

## Phase 2: Core Word List Curation & Layer-0 Seeds (`t1a`–`t1c`, `t2a`–`t2b`)

- **Dependencies:** Phase 1 complete (`models`, `loader`, `validator` passing).
- **Research links:** [research:L16](../research/20261127-01-simple-dictionary.md#L16), [research:L22-L23](../research/20261127-01-simple-dictionary.md#L22-L23), [research:L28-L37](../research/20261127-01-simple-dictionary.md#L28-L37), [research:L45](../research/20261127-01-simple-dictionary.md#L45), [research:L58](../research/20261127-01-simple-dictionary.md#L58).
- **Phase isolation strategy:** `data/core_wordlist.yaml` holds all ~420–450 curated lemmas and `forms` while `data/dictionary.yaml` holds the ~50 validated Layer-0 `seed` entries. This keeps `data/dictionary.yaml` 100% schema-valid before Layer 1+ definitions exist.
- **Phase success criteria:** `data/source_top500.json`, `data/core_wordlist.yaml` (420–450 curated lemmas), ~50 Layer-0 seeds in `data/dictionary.yaml` with `static/diagrams/*.svg`, and `pytest` (including `test_dataset_integrity.py`) passing with 0 errors.

### Task 2.1: Frequency Extraction & Core Word List Curation (`t1a`–`t1c`)

- **Files:** `scripts/curate_wordlist.py`, `scripts/suggest_forms.py` (optional authoring helper), `data/source_top500.json`, `data/core_wordlist.yaml`, `tests/simple_dict/test_curation.py`.
- **Spec:**
  - `scripts/curate_wordlist.py`: offline CLI using `wordfreq.top_n_list("de", 500, wordlist="best")` + `zipf_frequency` to export `data/source_top500.json` (replacing paid CELEX2 per [research:L16](../research/20261127-01-simple-dictionary.md#L16), [research:L29](../research/20261127-01-simple-dictionary.md#L29)), plus deterministic filter/merge helpers (`filter_raw_tokens`, `load_wordlist`).
  - `scripts/suggest_forms.py`: optional `simplemma==2.0.0` authoring helper only; never imported by `src/simple_dict/` ([research:L45](../research/20261127-01-simple-dictionary.md#L45)).
  - Curate `data/core_wordlist.yaml` (~420–450 entries with `id`, `lemma`, `pos`, `forms`, `freq_rank`): merge inflections (`dem`/`den`/`des` -> `der_art`, `bin`/`bist`/`ist` -> `sein`), restore German noun capitalization and `ß` (`Straße`, `groß`), remove proper names/bare numbers/abbreviations, and inject essential defining words (`Geld`, `Sinn`, `da`, `Teil`, `Art`, `Ding`, `tun`, `machen`, etc.).
- **TDD:**
  - RED: Stub `filter_raw_tokens` in `scripts/curate_wordlist.py`; write `tests/simple_dict/test_curation.py` (`xfail(strict=True)`) verifying digits/short abbreviations filtering and `core_wordlist.yaml` count (`420 <= n <= 450`), unique IDs, and `lemma in forms`.
  - GREEN / REFACTOR: Run curation script, finalize `data/core_wordlist.yaml`, implement helpers, remove `xfail`, run `pytest`.

### Task 2.2: Layer-0 Seed Selection, SVG Diagrams & Seed Integrity (`t2a`–`t2b`)

- **Files:** `data/dictionary.yaml`, `static/diagrams/*.svg`, `tests/simple_dict/test_dataset_integrity.py`.
- **Spec:**
  - Select ~50 foundational concrete/structural words (`45 <= seeds <= 55`) from `data/core_wordlist.yaml` (e.g., pronouns/determiners `ich`, `du`, `es`, `der_art`, `ein`; spatial/structural `in`, `auf`, `an`, `mit`, `von`, `und`, `oder`, `nicht`, `ja`, `nein`, `hier`, `da`; concrete nouns/verbs `Mensch`, `Frau`, `Mann`, `Kind`, `Haus`, `Wasser`, `Essen`, `Hand`, `Auge`, `Tag`, `Nacht`, `Sonne`, `Baum`, `Tier`, `Geld`, `gehen`, `sehen`, `geben`, `nehmen`, `sein`, `haben`, `klein`, `groß`, `gut`, `schlecht`, `eins`, `zwei`, `viel`).
  - Author clean minimal SVG diagrams under `static/diagrams/<id>.svg` for visual seeds alongside `emoji`, `gesture`, and simple German `example` sentences.
  - Create `tests/simple_dict/test_dataset_integrity.py`: verify `data/dictionary.yaml` loads cleanly, contains `45 <= seeds <= 55` valid Layer-0 seeds, every seed `id` exists in `data/core_wordlist.yaml`, and `validate_dictionary(entries, static_dir=Path("static"))` passes.
- **Verification:** Author seeds & SVGs; run `pytest tests/simple_dict/test_dataset_integrity.py` and full `pytest`.

## Phase 3: Layered German Definitions (`t4a`–`t4b`)

- **Dependencies:** Phase 2 complete (`data/core_wordlist.yaml` and Layer-0 seeds in `data/dictionary.yaml` passing).
- **Research links:** [research:L35-L44](../research/20261127-01-simple-dictionary.md#L35-L44), [research:L58](../research/20261127-01-simple-dictionary.md#L58), [research:L65](../research/20261127-01-simple-dictionary.md#L65), [research:L70](../research/20261127-01-simple-dictionary.md#L70).
- **Phase success criteria:** All ~420–450 words from `data/core_wordlist.yaml` are defined in `data/dictionary.yaml` with 0 `OutOfCoreTokenError`, 0 `LayerViolationError`, 0 `CycleError`, and `test_dataset_integrity.py` passing.

### Task 3.1: Author Layer 1 Definitions (`t4a`)

- **Files:** `data/dictionary.yaml`, `tests/simple_dict/test_dataset_integrity.py`.
- **Spec:**
  - Author ~80–120 high-utility Layer 1 `defined` entries (core verbs `machen`, `tun`, `kommen`, `sagen`, `wissen`, `wollen`, `können`, `müssen`, `brauchen`, `finden`, basic nouns/adjectives/conjunctions `Ding`, `Teil`, `Zeit`, `Ort`, `Grund`, `Art`, `weil`, `wenn`, `aber`, `sehr`, `neu`, `alt`) using **only** Layer-0 seed words and their `forms`. Use `[surface|lemma_id]` only when resolving intentional homographs.
  - Add Layer-1 existence check (`any(e.layer == 1 for e in entries)`) to `test_dataset_integrity.py` and run `pytest` after authoring.

### Task 3.2: Author Layer 2+ Definitions & Full Completeness Gate (`t4b`)

- **Files:** `data/dictionary.yaml`, `tests/simple_dict/test_dataset_integrity.py`.
- **Spec:**
  - Iteratively author Layer 2, Layer 3 (and Layer 4 if needed) definitions for all remaining entries from `data/core_wordlist.yaml` until 100% of curated lemmas are present in `data/dictionary.yaml`.
  - Update `tests/simple_dict/test_dataset_integrity.py` to enforce completeness:
    - Every `id` in `data/core_wordlist.yaml` is present in `data/dictionary.yaml`.
    - `420 <= len(entries) <= 450` and `45 <= len(seeds) <= 55`.
    - `validate_dictionary(entries, check_examples=False, static_dir=Path("static"))` succeeds with 0 errors and 0 cycles.
    - Every `defined` entry has at least one prerequisite chain reaching Layer 0 via `prerequisite_closure`.
  - Run full `pytest` and confirm `coverage.json` updates cleanly.

## Phase 4: FastAPI Backend, Learner UI, E2E & State Sync (`t5a`–`t5c`)

- **Dependencies:** Phase 3 complete (complete validated `data/dictionary.yaml`).
- **Research links:** [research:L13](../research/20261127-01-simple-dictionary.md#L13), [research:L18](../research/20261127-01-simple-dictionary.md#L18), [research:L47-L53](../research/20261127-01-simple-dictionary.md#L47-L53), [research:L59-L60](../research/20261127-01-simple-dictionary.md#L59-L60), [research:L66](../research/20261127-01-simple-dictionary.md#L66).
- **Phase success criteria:** All unit, integration, and E2E tests pass with `0` skipped tests, `coverage.json` generated, `.claude-gui/state.yaml` current, and `python3 setup/doctor.py` exits `0`.

### Task 4.1: Dictionary Service & FastAPI JSON API (`t5a`)

- **Files:** `src/simple_dict/service.py`, `src/simple_dict/app.py`, `tests/simple_dict/test_api.py`.
- **Spec (`service.py`):**
  - Pydantic response models: `WordSummary`, `LinkedToken` (`surface`, `lemma_id`, `layer`, `is_word`), `WordDetail` (`entry`, `definition_tokens`, `dependents`), `LayerSummary`, `GraphResponse`.
  - `DictionaryService(index: DictionaryIndex)`: `search_words(q=None, layer=None, pos=None) -> list[WordSummary]`, `get_word(word_id: str) -> WordDetail`, `list_layers() -> list[LayerSummary]`, `get_graph(word_id: str) -> GraphResponse`. Resolves each `definition` token to its lowest-layer valid candidate `< entry.layer` (or explicit tag) for clickable linking.
- **Spec (`app.py`):**
  - `create_app(dict_path: Path | None = None, static_dir: Path | None = None, templates_dir: Path | None = None) -> FastAPI` + module-level `app = create_app()` for `uvicorn simple_dict.app:app`.
  - JSON endpoints: `GET /api/health`, `GET /api/words?q=&layer=&pos=`, `GET /api/words/{id}`, `GET /api/layers`, `GET /api/graph/{id}`. Register `EntryNotFoundError` exception handler -> HTTP `404`.
- **TDD:**
  - RED: Stub `DictionaryService` methods & route handlers; write `test_api.py` (`xfail(strict=True)`) using `TestClient(create_app(...))` for `/api/health`, search/filter queries, `/api/words/{id}` linked tokens, `/api/layers`, `/api/graph/{id}` Layer-0 closure, and `404` negative paths on unknown ID.
  - GREEN / REFACTOR: Implement service & API routes; remove `xfail`; run `pytest tests/simple_dict/test_api.py`.

### Task 4.2: Learner UI Templates, Static Assets & UI Routes (`t5b`)

- **Pre-step:** Read `.gemini/config/plugins/modern-web-guidance-plugin/skills/modern-web-guidance/SKILL.md` and consult `modern-web-guidance` before writing HTML/CSS/JS ([research:L52](../research/20261127-01-simple-dictionary.md#L52)).
- **Files:** `templates/base.html`, `templates/index.html`, `templates/seeds.html`, `templates/word.html`, `templates/layer.html`, `static/styles.css`, `static/app.js`, `src/simple_dict/app.py`, `tests/simple_dict/test_ui_routes.py`.
- **Spec:**
  - Mount `StaticFiles(directory=static_dir)` at `/static` and configure `Jinja2Templates`. Use `templates.TemplateResponse(request=request, name=..., context=...)` ([research:L18](../research/20261127-01-simple-dictionary.md#L18)).
  - Routes:
    - `GET /`: search bar, layer/POS filters, quick Layer-0 seed strip, clickable word cards.
    - `GET /seeds`: responsive grid of ~50 Layer-0 seed cards (emoji, SVG diagram, gesture, example).
    - `GET /words/{id}`: word card with clickable definition tokens (`<a href="/words/{{ tok.lemma_id }}" data-lemma-id="...">`), inline/popover quick preview via `/api/words/{id}`, prerequisite chain to Layer 0, dependents list; `404` on unknown ID.
    - `GET /layers/{n}`: progressive study list for Layer `n`; `404` on non-existent layer.
- **TDD:**
  - RED: Add route stubs returning `501` / `NotImplementedError`; write `test_ui_routes.py` (`xfail(strict=True)`) asserting HTTP `200` & HTML content for `/`, `/seeds`, `/words/{id}`, `/layers/{n}`, presence of clickable `<a href="/words/...">` tokens and SVG `<img src="/static/diagrams/...">`, plus `404` on unknown word/layer.
  - GREEN / REFACTOR: Build accessible semantic templates/CSS/JS and UI routes; remove `xfail`; run `pytest tests/simple_dict/test_ui_routes.py`.

### Task 4.3: E2E Learner Flow, Full Coverage & State Hygiene (`t5c`)

- **Files:** `tests/e2e/test_learner_flow.py`, `.claude-gui/state.yaml`.
- **Spec (`tests/e2e/test_learner_flow.py`):** ([research:L60](../research/20261127-01-simple-dictionary.md#L60))
  - Mark `@pytest.mark.e2e`. Spin up live `uvicorn` on an ephemeral localhost port in a fixture and drive Playwright Chromium:
    1. Open `/`, search for a Layer 2+ word, navigate to `/words/{id}`.
    2. Click definition word links step-by-step until reaching a Layer-0 seed card displaying emoji/SVG/gesture/example.
    3. Visit `/seeds` and `/layers/1`, verify layer filtering and non-broken SVG diagram image loads (`naturalWidth > 0`).
- **Spec (`.claude-gui/state.yaml`):** (per `.agents/rules/state-hygiene.md` and [research:L66](../research/20261127-01-simple-dictionary.md#L66))
  - Update `structure` to include `core-engine` (`src/simple_dict/**`), `dictionary-data` (`data/**`, `scripts/**`), `web-app` (`templates/**`, `static/**`), and `e2e-tests` (`tests/**`).
  - Update `todos` (`t1`–`t5` children) to `done`, set `session.phase: implemented`, and refresh `updated` to current ISO-8601 timestamp.
- **Final Verification:**
  - Run `pytest` (all unit + integration + E2E tests pass, `0` skipped, `coverage.json` generated).
  - Run `python3 setup/doctor.py` and confirm exit code `0`.
