"""YAML loader and index builder for dictionary entries."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import yaml
from pydantic import ValidationError

from simple_dict.exceptions import SchemaValidationError
from simple_dict.models import DictionaryIndex, Entry


def load_entries(path: Path) -> list[Entry]:
    """Load and validate dictionary entries from a YAML file."""
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw_text)
    except (OSError, yaml.YAMLError) as exc:
        raise SchemaValidationError(f"Failed to read YAML from {path}: {exc}") from exc

    if isinstance(data, dict):
        items = data.get("entries")
    elif isinstance(data, list):
        items = data
    else:
        raise SchemaValidationError(f"{path}: expected a YAML list or mapping with 'entries'")

    if not isinstance(items, list):
        raise SchemaValidationError(f"{path}: 'entries' must be a list")

    entries: list[Entry] = []
    for idx, item in enumerate(items):
        try:
            entries.append(Entry.model_validate(item))
        except ValidationError as exc:
            raise SchemaValidationError(f"{path}: invalid entry at index {idx}: {exc}") from exc
    return entries


def build_index(entries: Sequence[Entry]) -> DictionaryIndex:
    """Construct a DictionaryIndex from validated entries."""
    entries_by_id: dict[str, Entry] = {}
    surface_map: dict[str, set[str]] = defaultdict(set)
    layer_buckets: dict[int, list[Entry]] = defaultdict(list)

    for entry in entries:
        if entry.id in entries_by_id:
            raise SchemaValidationError(f"Duplicate entry id: {entry.id}")
        entries_by_id[entry.id] = entry
        for form in entry.forms:
            surface_map[form.lower()].add(entry.id)
        layer_buckets[entry.layer].append(entry)

    return DictionaryIndex(
        entries_by_id=entries_by_id,
        surface_to_lemmas={k: frozenset(v) for k, v in surface_map.items()},
        layers={layer: tuple(bucket) for layer, bucket in sorted(layer_buckets.items())},
    )
