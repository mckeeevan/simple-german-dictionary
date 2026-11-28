"""Inflection matcher and strict layered DAG validator."""
from __future__ import annotations

import graphlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from simple_dict.exceptions import (
    CycleError,
    LayerViolationError,
    OutOfCoreTokenError,
    SchemaValidationError,
)
from simple_dict.loader import build_index
from simple_dict.models import DictionaryIndex, Entry
from simple_dict.tokenizer import Token, extract_word_tokens


@dataclass(frozen=True)
class ValidationReport:
    """Summary returned after validating all dictionary entries."""

    entry_count: int
    seed_count: int
    max_layer: int
    dependencies: dict[str, frozenset[str]]


def resolve_token(token: Token, index: DictionaryIndex) -> frozenset[str]:
    """Resolve a word token to matching entry IDs in the dictionary index."""
    if token.explicit_lemma_id is not None:
        if token.explicit_lemma_id in index.entries_by_id:
            return frozenset({token.explicit_lemma_id})
        return frozenset()
    return index.surface_to_lemmas.get(token.surface.lower(), frozenset())


def resolve_text_dependencies(
    entry: Entry,
    text: str,
    index: DictionaryIndex,
) -> frozenset[str]:
    """Resolve all word tokens in text to strict lower-layer entry IDs."""
    deps: set[str] = set()
    for token in extract_word_tokens(text):
        candidates = resolve_token(token, index)
        if not candidates:
            raise OutOfCoreTokenError(
                f"{entry.id}: token {token.surface!r} is not in the core word list"
            )
        lower = [
            cid for cid in candidates if index.entries_by_id[cid].layer < entry.layer
        ]
        if not lower:
            raise LayerViolationError(
                f"{entry.id} (layer {entry.layer}): token {token.surface!r} "
                f"resolves only to same/higher layers {sorted(candidates)}"
            )
        chosen = min(lower, key=lambda cid: (index.entries_by_id[cid].layer, cid))
        deps.add(chosen)
    return frozenset(deps)


def check_acyclic(edges: Mapping[str, frozenset[str] | set[str]]) -> None:
    """Verify the dependency graph has no cycles using graphlib.TopologicalSorter."""
    try:
        graphlib.TopologicalSorter(edges).prepare()
    except graphlib.CycleError as exc:
        raise CycleError(f"Cycle detected in dictionary dependencies: {exc}") from exc


def validate_dictionary(
    entries: Sequence[Entry],
    *,
    check_examples: bool = False,
    static_dir: Path | None = None,
) -> ValidationReport:
    """Validate core-list membership, strict lower-layer ordering, DAG acyclicity, and SVG files."""
    index = build_index(entries)

    if static_dir is not None:
        for entry in entries:
            if entry.diagram is not None and not (static_dir / entry.diagram).is_file():
                raise SchemaValidationError(
                    f"{entry.id}: missing diagram file {static_dir / entry.diagram}"
                )

    dependencies: dict[str, frozenset[str]] = {}
    for entry in entries:
        if entry.layer == 0:
            dependencies[entry.id] = frozenset()
            continue
        assert entry.definition is not None
        deps = set(resolve_text_dependencies(entry, entry.definition, index))
        if check_examples and entry.example:
            deps.update(resolve_text_dependencies(entry, entry.example, index))
        dependencies[entry.id] = frozenset(deps)

    check_acyclic(dependencies)

    seed_count = sum(1 for e in entries if e.kind == "seed")
    max_layer = max((e.layer for e in entries), default=0)
    return ValidationReport(
        entry_count=len(entries),
        seed_count=seed_count,
        max_layer=max_layer,
        dependencies=dependencies,
    )
