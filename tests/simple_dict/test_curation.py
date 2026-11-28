"""Tests for Task 2.1 frequency export and core word list curation."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import get_args

import pytest

from simple_dict.models import PartOfSpeech

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import curate_wordlist  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
VALID_POS = set(get_args(PartOfSpeech))


def test_filter_raw_tokens_removes_noise_and_keeps_german_words() -> None:
    raw = ["123", "42", "x", "z.b.", "bzw.", "etc.", "ca.", "häuser", "straße", "da"]
    assert curate_wordlist.filter_raw_tokens(raw) == ["häuser", "straße", "da"]


def test_source_top500_exists_and_has_expected_shape() -> None:
    path = DATA_DIR / "source_top500.json"
    assert path.is_file()
    items = json.loads(path.read_text(encoding="utf-8"))
    assert len(items) == 500
    assert {"token", "rank", "zipf"} <= set(items[0])
    assert items[0]["rank"] == 1


def test_core_wordlist_count_schema_and_essential_words() -> None:
    entries = curate_wordlist.load_wordlist(DATA_DIR / "core_wordlist.yaml")
    assert 600 <= len(entries) <= 660

    seen_ids: set[str] = set()
    lemmas: set[str] = set()
    for item in entries:
        assert item["id"] not in seen_ids
        seen_ids.add(item["id"])
        assert item["pos"] in VALID_POS
        assert item["lemma"] in item["forms"]
        lemmas.add(item["lemma"])

    for required in (
        "Geld",
        "Sinn",
        "da",
        "Haus",
        "Wasser",
        "Sonne",
        "schön",
        "Arbeit",
        "Gefühl",
        "der",
        "machen",
    ):
        assert required in lemmas, f"Missing required core word: {required}"
