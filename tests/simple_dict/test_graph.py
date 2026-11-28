"""Tests for simple_dict.graph."""
from __future__ import annotations

import pytest

from simple_dict.exceptions import EntryNotFoundError
from simple_dict.graph import build_dependency_graph, dependents_of, prerequisite_closure
from simple_dict.loader import build_index
from simple_dict.models import Entry


def _sample_index():
    entries = [
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=["Haus"],
            example="Das Haus.",
            emoji="🏠",
        ),
        Entry(
            id="gut",
            lemma="gut",
            pos="adj",
            layer=0,
            kind="seed",
            forms=["gut"],
            example="Das ist gut.",
            emoji="👍",
        ),
        Entry(
            id="heim",
            lemma="Heim",
            pos="noun",
            layer=1,
            kind="defined",
            forms=["Heim"],
            definition="gut Haus",
        ),
        Entry(
            id="dorf",
            lemma="Dorf",
            pos="noun",
            layer=2,
            kind="defined",
            forms=["Dorf"],
            definition="Heim",
        ),
    ]
    return build_index(entries)


def test_prerequisite_closure_reaches_layer_zero() -> None:
    index = _sample_index()
    graph = build_dependency_graph(index)
    assert graph["dorf"] == frozenset({"heim"})
    result = prerequisite_closure("dorf", index)
    assert result.root_id == "dorf"
    assert set(result.layers) == {0, 1, 2}
    assert {e.id for e in result.layers[0]} == {"haus", "gut"}
    assert result.prerequisites["heim"] == ("gut", "haus") or set(result.prerequisites["heim"]) == {"haus", "gut"}
    assert result.dependents == ()


def test_dependents_of_and_unknown_entry_raises() -> None:
    index = _sample_index()
    assert {e.id for e in dependents_of("haus", index)} == {"heim"}
    assert [e.id for e in dependents_of("heim", index)] == ["dorf"]
    with pytest.raises(EntryNotFoundError):
        prerequisite_closure("unknown", index)
    with pytest.raises(EntryNotFoundError):
        dependents_of("unknown", index)
