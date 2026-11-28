# Simple German Dictionary — Research

Target path: `planning/research/20261127-01-simple-dictionary.md`  
Runtime target: Python `3.13.5` (Python 3.13 bugfix end `2026-10-01`, security EOL `2029-10-01`).

## 1. Research Executed

| Source / Query | Key Verified Finding |
| :--- | :--- |
| `profile.yaml` | `tools: [claude, copilot, antigravity, qwen, codex]`, `model.tier: mid`, `stacks: [base, python-fastapi]`. |
| `pytest.ini` | `addopts = --cov --cov-report=json:coverage.json` is globally active for GUI coverage reporting. |
| `.claude-gui/state.yaml` | `structure` currently lists kit parts (`setup`, `sync`, `stacks`, `agents`, `hooks-tools`, `tests`); `todos` covers `t1`–`t5`. |
| `stacks/python-fastapi/rules/*.md` | `python.md` requires type annotations, `pathlib.Path`, Pydantic/dataclass boundaries, `tests/test_<module>.py`. `api-authorization.md` & `fastapi-transactions.md` apply to auth/DB routes; still keep route vs service separation. |
| `setup/doctor.py`, `tests/test_doctor.py` | `doctor.py` enforces `state.yaml` freshness (`updated` within 15 min of `events.jsonl`) and manifest/lint gates. |
| `.gitignore` | Ignores `coverage.json`, `.coverage`, `.pytest_cache/`, `vendor/`, `.claude-gui/`. |
| Web: CELEX2 / SUBTLEX-DE / Leipzig / `wordfreq` | CELEX2 (`LDC96L14`) costs $300 USD (non-commercial). SUBTLEX-DE (`osf.io/py9ba`) has custom restricted terms. Leipzig Corpora is `CC BY`. `wordfreq==3.1.1` (Apache-2.0 code, CC BY-SA 4.0 data, sunsetted ~2021, tested through Python 3.12) aggregates OpenSubtitles/Wikipedia/Books and returns lowercased, `ß`→`ss` folded surface tokens (`top_n_list("de", n)`). |
| Web: `simplemma` / `spaCy` / `HanTa` / stdlib `graphlib` | `simplemma==2.0.0` (MIT, Aug 2026, Python `>=3.10`) is fast/rule-based (~0.97 acc.) but context-blind on German homographs/suppletive verbs (`sein`, `haben`, `werden`, `der`). `spaCy` `3.8.5+` requires external `de_core_news_sm`. `HanTa==1.2.0` is `LGPL-3.0-or-later`. Python 3.13 stdlib `graphlib.TopologicalSorter` detects cycles via `CycleError`. |
| Web: FastAPI stack PyPI & docs | Latest verified versions supporting Python 3.13: `fastapi==0.165.0` (Nov 2026, Python `>=3.11`), `pydantic==2.14.4` (Nov 2026, Python `>=3.10`), `uvicorn==0.54.0`, `jinja2==3.1.6` (BSD-3-Clause), `httpx==0.28.1` (BSD-3-Clause), `pytest==9.2.0` (Oct 2026), `pytest-cov==7.1.0` (Mar 2026). FastAPI `TemplateResponse(request=request, name=..., context=...)` + `StaticFiles` is current official pattern. |

## 2. Key Discoveries

1. **Frequency extraction caveats (`wordfreq`):** `wordfreq` counts raw surface tokens, not lemmas, and lowercases everything (`ß`→`ss`). Top-500 raw output mixes inflections (`dem`, `den`, `des`, `bin`, `bist`, `ist`), proper names, numbers, and abbreviations. Curation requires: (a) merging inflections into one lemma, (b) restoring German noun capitalization and `ß` (`Straße`, `groß`), (c) adding essential defining words (`Geld`, `Sinn`, `da`).
2. **Closed-vocabulary validation eliminates NLP nondeterminism:** Because the entire dictionary is closed at ~420–450 lemmas, storing each entry's valid inflected `forms` directly yields deterministic, millisecond-fast, zero-ML-dependency lookup. Ambiguous surface tokens (e.g., `sein` verb vs. possessive) resolve cleanly via `surface_lower -> set[lemma_id]` (valid at Layer `L` if a matching lemma exists at `< L`, with optional `[surface|lemma_id]` inline markup when explicit disambiguation is desired).
3. **Existing repo conventions:** `pytest.ini` already enables `--cov`; adding application packages (e.g., `src/simple_dict/`) must align with `pyproject.toml` `[tool.pytest.ini_options]` / `[tool.coverage.run]` so existing `tests/test_*.py` and new tests both emit `coverage.json` cleanly.

## 3. Recommended Approach

### 3.1 Frequency Sourcing & Curation Pipeline
- **Source:** Use `wordfreq==3.1.1` once offline (optional `[curation]` extra or Python 3.12/3.13 script) to export `data/source_top500.json` (`top_n_list("de", 500, wordlist="best")` + Zipf scores).
- **Curation:** Run a deterministic curation script + human review producing `data/dictionary.yaml` (~420–450 lemmas): filter inflections/names/numbers/abbreviations, restore standard orthography (`ÄÖÜäöüß`), inject defining words (`Geld`, `Sinn`, `da`), and mark ~50 concrete/structural words as `layer: 0` (`kind: seed`). Runtime has **zero** dependency on `wordfreq` or external corpora.

### 3.2 Data Storage & Schema (`data/dictionary.yaml` + Pydantic v2)
- Store all entries in version-controlled `data/dictionary.yaml` (human-diffable, ~150 KB, parsed via `pyyaml`, cached at startup in a frozen `DictionaryIndex` dataclass).
- **Entry schema (`Entry` Pydantic model):**
  - `id: str` (unique slug, e.g., `sein`, `haus`, `der_art`), `lemma: str`, `pos: Literal["noun","verb","adj","adv","prep","conj","pron","det","part","num"]`, `layer: int` (`>= 0`), `kind: Literal["seed","defined"]`, `forms: list[str]` (all accepted inflected surface forms including `lemma`), `freq_rank: int | None`.
  - **Layer 0 (`kind == "seed"`, ~50 words):** `definition: None`, `example: str` (required), and at least one multimodal anchor: `emoji: str | None`, `diagram: str | None` (relative path under `static/diagrams/*.svg`), `gesture: str | None`.
  - **Layer >= 1 (`kind == "defined"`):** `definition: str` (required, non-empty simple German), `example: str | None`, optional `emoji: str | None`.

### 3.3 Tokenizer, Inflection Matcher & Strict DAG Validator
- **Tokenizer (`services/tokenizer.py`):** Regex extracting German word tokens (`[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)?`) plus optional `[surface|lemma_id]` disambiguation tags; rejects bare digits unless defined as core words.
- **Validator (`services/validator.py`):**
  1. Build `surface_to_lemmas: dict[str, set[str]]` from every entry's `forms` (lowercased key + exact-case check for nouns).
  2. For each `layer >= 1` entry, every token in `definition` (and `example`, if strictly checked) must resolve to at least one `lemma_id` with `entry.layer < current.layer`. Unknown tokens fail as `OutOfCoreTokenError`; tokens at `>= current.layer` fail as `LayerViolationError`.
  3. Build dependency graph `{entry.id: referenced_lemma_ids}` and run `graphlib.TopologicalSorter(graph).prepare()`, raising `CycleError` on any cycle (redundant safety net alongside strict `< layer`).
- Use `simplemma==2.0.0` **only** in an optional dev/authoring helper (`scripts/suggest_forms.py`) to propose candidate inflections when authoring `forms`; never at runtime or in validation truth.

### 3.4 Backend & Learner Frontend Stack
- **Dependencies (runtime):** `fastapi==0.165.0`, `pydantic==2.14.4`, `uvicorn==0.54.0`, `jinja2==3.1.6`, `pyyaml`. (**Dev/test:** `pytest==9.2.0`, `pytest-cov==7.1.0`, `httpx==0.28.1`, `pytest-playwright` optional for E2E).
- **Layout:** `src/simple_dict/` (`models.py`, `loader.py`, `tokenizer.py`, `validator.py`, `graph.py`, `app.py`), `templates/` (Jinja2), `static/` (CSS, vanilla JS, `diagrams/*.svg`), `data/dictionary.yaml`.
- **API & Routes:**
  - JSON API: `GET /api/health`, `GET /api/words?q=&layer=&pos=`, `GET /api/words/{id}` (includes parsed definition tokens with target `lemma_id` + `layer`), `GET /api/layers`, `GET /api/graph/{id}` (prerequisite DAG to Layer 0 + dependent words).
  - Learner UI (Jinja2 + semantic HTML/CSS/vanilla JS): `/` (search + layer filter + quick seed bar), `/seeds` (visual grid of ~50 Layer-0 cards showing emoji/SVG/gesture/example), `/words/{id}` (clickable definition words that link or popover-preview lower-layer meanings down to Layer 0), `/layers/{n}` (progressive study path). Consult `modern-web-guidance` skill before implementing HTML/CSS/JS.

## 4. Testing Strategy

| Level | Existing Tests Affected | New Tests Needed | What Only This Level Proves |
| :--- | :--- | :--- | :--- |
| **Unit** | None (`tests/test_doctor.py` untouched; check `--cov` scope in `pyproject.toml`). | `test_models.py` (seed media/no-def rules, defined requires def); `test_tokenizer.py` (umlauts, `ß`, punctuation, hyphens, `[surface\|id]`); `test_validator.py` (valid DAG, self-cycle, 2/3-node `CycleError`, forward/same-layer violation, out-of-core token, inflection resolution, homograph edge cases); `test_dataset_integrity.py` (validates full `data/dictionary.yaml` has ~420–450 words, ~50 seeds, 0 errors). | Exact rule enforcement of tokenizer, inflection matching, cycle/layer logic, and actual curated dataset integrity. |
| **Integration** | `pytest.ini` coverage aggregation must include `src/simple_dict/`. | `test_api.py` via FastAPI `TestClient` (`httpx`): `/api/health`, `/api/words` search/filter, `/api/words/{id}` token links + 404 negative path, `/api/layers`, `/api/graph/{id}` prerequisite closure reaches Layer 0; `test_ui_routes.py` checking HTML status 200 & template rendering for `/`, `/seeds`, `/words/{id}`, `/layers/{n}`. | FastAPI routing, Pydantic serialization, Jinja2 template context wiring, static asset mounting, and HTTP error contracts. |
| **E2E** | None (keep `tests/e2e/` separately runnable or marked if headless browser optional in CI). | `tests/e2e/test_learner_flow.py` (Playwright against live Uvicorn): search a Layer 2+ word, click an underlined word in its definition to navigate/preview down to a Layer-0 seed card showing emoji/SVG/gesture/example, and filter by layer. | Real browser DOM rendering, clickable token navigation, SVG/media loading, and keyboard/accessibility interaction. |

## 5. Implementation Guidance

1. **Phase 1 — Core Engine & Schema (`t3a`–`t3c`):** Create `pyproject.toml` (dependencies + coverage `source`), `src/simple_dict/models.py`, `loader.py`, `tokenizer.py`, `validator.py`, `graph.py`, plus full unit tests (including `CycleError` and negative cases).
2. **Phase 2 — Word List, Seeds & Definitions (`t1`, `t2`, `t4`):** Export `data/source_top500.json`, curate ~420–450 lemmas + explicit `forms`, author ~50 Layer-0 seeds (with SVG diagrams in `static/diagrams/`), then author Layer 1, Layer 2, ... definitions iteratively with `test_dataset_integrity.py` passing at every layer.
3. **Phase 3 — FastAPI Backend & Learner UI (`t5`):** Implement `app.py` routes + Jinja2 templates + static CSS/JS (following `modern-web-guidance` skill), add integration & E2E tests, update `.claude-gui/state.yaml` (`structure`, `todos`, `updated`), and run `pytest` + `python3 setup/doctor.py`.

**Success Criteria:**
- `pytest` passes with `coverage.json` generated and `0` skipped/weakened tests.
- `data/dictionary.yaml` contains ~50 Layer-0 seeds and ~420–450 total entries; validator proves 0 out-of-core tokens, 0 same/upward-layer references, and 0 cycles.
- Learner can look up any defined word in the UI and follow clickable definitions all the way down to visual/example Layer-0 seeds.
- `python3 setup/doctor.py` exits `0`.
