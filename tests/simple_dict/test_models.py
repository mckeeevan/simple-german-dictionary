"""Tests for simple_dict.models."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from simple_dict.models import Entry


def test_valid_seed_entry() -> None:
    entry = Entry(
        id="haus",
        lemma="Haus",
        pos="noun",
        layer=0,
        kind="seed",
        forms=["Haus", "Hauses", "Häuser"],
        example="Das Haus ist groß.",
        emoji="🏠",
        diagram="diagrams/haus.svg",
    )
    assert entry.layer == 0
    assert entry.emoji == "🏠"
    with pytest.raises(ValidationError):
        entry.lemma = "Other"  # type: ignore[misc]


def test_valid_defined_entry() -> None:
    entry = Entry(
        id="machen",
        lemma="machen",
        pos="verb",
        layer=1,
        kind="defined",
        forms=["machen", "macht", "gemacht"],
        definition="etwas tun",
    )
    assert entry.layer == 1
    assert entry.definition == "etwas tun"


def test_seed_rejects_definition() -> None:
    with pytest.raises(ValidationError):
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=["Haus"],
            definition="ein Ort",
            example="Das Haus.",
            emoji="🏠",
        )


def test_seed_requires_example_and_anchor() -> None:
    with pytest.raises(ValidationError):
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=["Haus"],
            example="   ",
            emoji="🏠",
        )
    with pytest.raises(ValidationError):
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=["Haus"],
            example="Das Haus.",
        )


def test_seed_layer_and_diagram_constraints() -> None:
    with pytest.raises(ValidationError):
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=1,
            kind="seed",
            forms=["Haus"],
            example="Das Haus.",
            emoji="🏠",
        )
    for bad_diagram in ("/abs/haus.svg", "../haus.svg", "diagrams/haus.png"):
        with pytest.raises(ValidationError):
            Entry(
                id="haus",
                lemma="Haus",
                pos="noun",
                layer=0,
                kind="seed",
                forms=["Haus"],
                example="Das Haus.",
                diagram=bad_diagram,
            )


def test_defined_requires_positive_layer_and_definition() -> None:
    with pytest.raises(ValidationError):
        Entry(
            id="machen",
            lemma="machen",
            pos="verb",
            layer=0,
            kind="defined",
            forms=["machen"],
            definition="etwas tun",
        )
    with pytest.raises(ValidationError):
        Entry(
            id="machen",
            lemma="machen",
            pos="verb",
            layer=1,
            kind="defined",
            forms=["machen"],
            definition="  ",
        )


def test_forms_must_be_non_empty_and_include_lemma() -> None:
    with pytest.raises(ValidationError):
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=[],
            example="Das Haus.",
            emoji="🏠",
        )
    with pytest.raises(ValidationError):
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=["Häuser"],
            example="Das Haus.",
            emoji="🏠",
        )
