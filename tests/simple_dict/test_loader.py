"""Tests for simple_dict.loader."""
from __future__ import annotations

from pathlib import Path

import pytest

from simple_dict.exceptions import SchemaValidationError
from simple_dict.loader import build_index, load_entries
from simple_dict.models import Entry


def test_load_entries_from_mapping_and_root_list(tmp_path: Path) -> None:
    yaml_mapping = tmp_path / "dict_map.yaml"
    yaml_mapping.write_text(
        """entries:
  - id: haus
    lemma: Haus
    pos: noun
    layer: 0
    kind: seed
    forms: [Haus, Häuser]
    example: Das Haus ist groß.
    emoji: "🏠"
""",
        encoding="utf-8",
    )
    entries = load_entries(yaml_mapping)
    assert len(entries) == 1
    assert entries[0].id == "haus"

    yaml_list = tmp_path / "dict_list.yaml"
    yaml_list.write_text(
        """- id: gut
  lemma: gut
  pos: adj
  layer: 0
  kind: seed
  forms: [gut]
  example: Das ist gut.
  emoji: "👍"
""",
        encoding="utf-8",
    )
    assert load_entries(yaml_list)[0].id == "gut"


def test_load_entries_invalid_yaml_or_schema_raises(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("entries: [\n  unclosed", encoding="utf-8")
    with pytest.raises(SchemaValidationError):
        load_entries(bad_yaml)

    bad_entry = tmp_path / "bad_entry.yaml"
    bad_entry.write_text(
        """entries:
  - id: bad
    lemma: bad
    pos: noun
    layer: 0
    kind: seed
    forms: [bad]
    example: no anchor
""",
        encoding="utf-8",
    )
    with pytest.raises(SchemaValidationError):
        load_entries(bad_entry)


def test_build_index_maps_forms_and_rejects_duplicates() -> None:
    seed = Entry(
        id="haus",
        lemma="Haus",
        pos="noun",
        layer=0,
        kind="seed",
        forms=["Haus", "Häuser"],
        example="Das Haus.",
        emoji="🏠",
    )
    defined = Entry(
        id="klein_haus",
        lemma="Hütte",
        pos="noun",
        layer=1,
        kind="defined",
        forms=["Hütte"],
        definition="ein Haus",
    )
    index = build_index([seed, defined])
    assert set(index.entries_by_id) == {"haus", "klein_haus"}
    assert index.surface_to_lemmas["häuser"] == frozenset({"haus"})
    assert len(index.layers[0]) == 1
    assert index.layers[1][0].id == "klein_haus"

    with pytest.raises(SchemaValidationError):
        build_index([seed, seed])
