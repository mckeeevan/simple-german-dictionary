"""Dataset integrity tests for data/dictionary.yaml and static/diagrams/."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from simple_dict.graph import prerequisite_closure
from simple_dict.loader import build_index, load_entries
from simple_dict.tokenizer import extract_word_tokens
from simple_dict.validator import validate_dictionary

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT_DIR / "data"
STATIC_DIR = ROOT_DIR / "static"

sys.path.insert(0, str(ROOT_DIR / "scripts"))
import curate_wordlist  # noqa: E402


def test_dictionary_completeness_layers_and_dag() -> None:
    entries = load_entries(DATA_DIR / "dictionary.yaml")
    report = validate_dictionary(entries, check_examples=False, static_dir=STATIC_DIR)
    assert 420 <= report.entry_count <= 450
    assert 80 <= report.seed_count <= 95
    assert report.max_layer >= 2

    wordlist = {item["id"]: item for item in curate_wordlist.load_wordlist(DATA_DIR / "core_wordlist.yaml")}
    assert {entry.id for entry in entries} == set(wordlist)

    index = build_index(entries)
    for entry in entries:
        assert entry.lemma == wordlist[entry.id]["lemma"]
        assert entry.pos == wordlist[entry.id]["pos"]
        if entry.kind == "defined":
            closure = prerequisite_closure(entry.id, index)
            assert 0 in closure.layers, f"{entry.id} does not reach Layer 0"


def test_definition_quality_lints() -> None:
    entries = load_entries(DATA_DIR / "dictionary.yaml")
    seen_defs: dict[str, str] = {}
    draft_markers = ("? nein:", "todo", "fixme")

    for entry in entries:
        if entry.kind != "defined":
            continue
        assert entry.definition is not None
        normalized = re.sub(r"\s+", " ", entry.definition.strip()).casefold()

        for marker in draft_markers:
            assert marker not in normalized, f"{entry.id}: draft artifact {marker!r} in {entry.definition!r}"

        assert normalized not in seen_defs, (
            f"{entry.id}: duplicate definition matches {seen_defs[normalized]} ({entry.definition!r})"
        )
        seen_defs[normalized] = entry.id

        for segment in re.split(r"[.,;!?—:]+", entry.definition):
            tokens = [tok.surface.casefold() for tok in extract_word_tokens(segment)]
            for prev, curr in zip(tokens, tokens[1:]):
                assert prev != curr, f"{entry.id}: consecutive duplicate word {curr!r} in {entry.definition!r}"
