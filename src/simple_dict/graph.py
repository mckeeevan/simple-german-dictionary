"""Dependency graph queries for dictionary entries."""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

from simple_dict.exceptions import EntryNotFoundError
from simple_dict.models import DictionaryIndex, Entry
from simple_dict.validator import resolve_text_dependencies


@dataclass(frozen=True)
class GraphResult:
    """Prerequisite closure down to Layer 0 and direct dependents for an entry."""

    root_id: str
    prerequisites: dict[str, tuple[str, ...]]
    layers: dict[int, tuple[Entry, ...]]
    dependents: tuple[Entry, ...]


def build_dependency_graph(index: DictionaryIndex) -> dict[str, frozenset[str]]:
    """Build directed lower-layer dependency edges for every entry in the index."""
    graph: dict[str, frozenset[str]] = {}
    for entry_id, entry in index.entries_by_id.items():
        if entry.layer == 0 or entry.definition is None:
            graph[entry_id] = frozenset()
        else:
            graph[entry_id] = resolve_text_dependencies(entry, entry.definition, index)
    return graph


def dependents_of(entry_id: str, index: DictionaryIndex) -> tuple[Entry, ...]:
    """Return all entries whose definitions directly reference entry_id."""
    if entry_id not in index.entries_by_id:
        raise EntryNotFoundError(f"Unknown dictionary entry: {entry_id}")
    graph = build_dependency_graph(index)
    deps = [
        index.entries_by_id[other_id]
        for other_id, targets in graph.items()
        if entry_id in targets
    ]
    return tuple(sorted(deps, key=lambda e: (e.layer, e.id)))


def prerequisite_closure(entry_id: str, index: DictionaryIndex) -> GraphResult:
    """Return the transitive lower-layer prerequisite closure and dependents for entry_id."""
    if entry_id not in index.entries_by_id:
        raise EntryNotFoundError(f"Unknown dictionary entry: {entry_id}")

    graph = build_dependency_graph(index)
    visited: set[str] = {entry_id}
    queue: deque[str] = deque([entry_id])
    prerequisites: dict[str, tuple[str, ...]] = {}

    while queue:
        current = queue.popleft()
        targets = tuple(sorted(graph.get(current, frozenset())))
        prerequisites[current] = targets
        for dep_id in targets:
            if dep_id not in visited:
                visited.add(dep_id)
                queue.append(dep_id)

    layer_buckets: dict[int, list[Entry]] = defaultdict(list)
    for eid in sorted(visited):
        entry = index.entries_by_id[eid]
        layer_buckets[entry.layer].append(entry)

    return GraphResult(
        root_id=entry_id,
        prerequisites=prerequisites,
        layers={
            layer: tuple(sorted(bucket, key=lambda e: e.id))
            for layer, bucket in sorted(layer_buckets.items())
        },
        dependents=dependents_of(entry_id, index),
    )
