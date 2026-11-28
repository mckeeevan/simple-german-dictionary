"""Tests for simple_dict.validator."""
from __future__ import annotations

from pathlib import Path

import pytest

from simple_dict.exceptions import (
    CycleError,
    LayerViolationError,
    OutOfCoreTokenError,
    SchemaValidationError,
)
from simple_dict.loader import build_index
from simple_dict.models import Entry
from simple_dict.tokenizer import Token
from simple_dict.validator import check_acyclic, resolve_token, validate_dictionary


def _seed(eid: str, lemma: str, forms: list[str] | None = None, diagram: str | None = None) -> Entry:
    return Entry(
        id=eid,
        lemma=lemma,
        pos="noun" if lemma[0].isupper() else "verb",
        layer=0,
        kind="seed",
        forms=forms or [lemma],
        example=f"Das ist {lemma}.",
        emoji="🔹" if diagram is None else None,
        diagram=diagram,
    )


def _defined(eid: str, lemma: str, layer: int, definition: str, example: str | None = None) -> Entry:
    return Entry(
        id=eid,
        lemma=lemma,
        pos="noun" if lemma[0].isupper() else "verb",
        layer=layer,
        kind="defined",
        forms=[lemma],
        definition=definition,
        example=example,
    )


def test_validate_dictionary_valid_multilayer_dag() -> None:
    entries = [
        _seed("haus", "Haus", ["Haus", "Häuser"]),
        _seed("gut", "gut", ["gut", "gute"]),
        _defined("ort", "Ort", 1, "gute Häuser"),
        _defined("stadt", "Stadt", 2, "Ort mit Haus"),
    ]
    with pytest.raises(OutOfCoreTokenError):
        validate_dictionary(entries)  # 'mit' not in core yet

    entries.append(_seed("mit", "mit"))
    report = validate_dictionary(entries)
    assert report.entry_count == 5
    assert report.seed_count == 3
    assert report.max_layer == 2
    assert report.dependencies["ort"] == frozenset({"gut", "haus"})
    assert report.dependencies["stadt"] == frozenset({"ort", "mit", "haus"})


def test_validate_dictionary_rejects_same_and_upward_layer() -> None:
    base = [_seed("haus", "Haus")]
    same_layer = base + [
        _defined("a", "Aaa", 1, "Haus"),
        _defined("b", "Bbb", 1, "Aaa"),
    ]
    with pytest.raises(LayerViolationError):
        validate_dictionary(same_layer)

    upward = base + [
        _defined("a", "Aaa", 1, "Bbb"),
        _defined("b", "Bbb", 2, "Haus"),
    ]
    with pytest.raises(LayerViolationError):
        validate_dictionary(upward)


def test_homograph_layer_resolution_and_explicit_tag() -> None:
    entries = [
        _seed("sein_verb", "sein", ["sein", "ist"]),
        _seed("gut", "gut"),
        _defined("wahr", "wahr", 1, "gut sein"),
        _defined("sein_det", "sein", 2, "gut"),
    ]
    report = validate_dictionary(entries)
    assert report.dependencies["wahr"] == frozenset({"gut", "sein_verb"})

    bad_explicit = [
        _seed("sein_verb", "sein"),
        _seed("gut", "gut"),
        _defined("wahr", "wahr", 1, "gut [sein|sein_det]"),
        _defined("sein_det", "sein", 2, "gut"),
    ]
    with pytest.raises(LayerViolationError):
        validate_dictionary(bad_explicit)

    index = build_index(entries)
    unknown_tok = Token(surface="sein", explicit_lemma_id="missing", start=0, end=4, is_word=True)
    assert resolve_token(unknown_tok, index) == frozenset()


def test_check_examples_and_static_diagrams(tmp_path: Path) -> None:
    entries = [_seed("haus", "Haus", diagram="diagrams/haus.svg")]
    with pytest.raises(SchemaValidationError):
        validate_dictionary(entries, static_dir=tmp_path)

    svg = tmp_path / "diagrams" / "haus.svg"
    svg.parent.mkdir(parents=True)
    svg.write_text("<svg></svg>", encoding="utf-8")
    assert validate_dictionary(entries, static_dir=tmp_path).seed_count == 1

    entries.append(_defined("ort", "Ort", 1, "Haus", example="Ein fremdwort."))
    assert validate_dictionary(entries, check_examples=False).entry_count == 2
    with pytest.raises(OutOfCoreTokenError):
        validate_dictionary(entries, check_examples=True)


def test_check_acyclic_detects_cycles() -> None:
    check_acyclic({"a": frozenset(), "b": frozenset({"a"})})
    with pytest.raises(CycleError):
        check_acyclic({"a": frozenset({"a"})})
    with pytest.raises(CycleError):
        check_acyclic({"a": frozenset({"b"}), "b": frozenset({"a"})})
    with pytest.raises(CycleError):
        check_acyclic({"a": frozenset({"b"}), "b": frozenset({"c"}), "c": frozenset({"a"})})
