"""Dataset integrity tests for data/dictionary.yaml and static/diagrams/."""
from __future__ import annotations

import sys
from pathlib import Path

from simple_dict.graph import prerequisite_closure
from simple_dict.loader import build_index, load_entries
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
    assert 45 <= report.seed_count <= 55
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
