#!/usr/bin/env python3
"""Export validated Simple German Dictionary entries to Markdown and JSON."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from simple_dict.loader import load_entries
from simple_dict.models import Entry
from simple_dict.validator import validate_dictionary


def _by_layer(entries: Sequence[Entry]) -> dict[int, list[Entry]]:
    grouped: dict[int, list[Entry]] = defaultdict(list)
    for entry in entries:
        grouped[entry.layer].append(entry)
    for bucket in grouped.values():
        bucket.sort(key=lambda e: (e.lemma.casefold(), e.id))
    return dict(sorted(grouped.items()))


def render_markdown(entries: Sequence[Entry]) -> str:
    """Render all dictionary entries into a readable layered Markdown document."""
    grouped = _by_layer(entries)
    lines: list[str] = [
        "# Simple German Dictionary",
        "",
        "Every defined word uses only simpler words from lower layers, grounded by Layer 0 seed words.",
        "",
        "## Summary",
        "",
        "| Layer | Role | Entries |",
        "| :--- | :--- | ---: |",
    ]
    for layer, bucket in grouped.items():
        role = "Seeds (emoji, diagram, gesture, example)" if layer == 0 else f"Defined using Layers 0-{layer - 1}"
        lines.append(f"| Layer {layer} | {role} | {len(bucket)} |")
    lines.append(f"| **Total** | **Core vocabulary** | **{len(entries)}** |")
    lines.append("")

    seeds = grouped.get(0, [])
    lines.extend(["## Layer 0 — Seed Words", ""])
    for entry in seeds:
        anchors: list[str] = []
        if entry.emoji:
            anchors.append(entry.emoji)
        if entry.gesture:
            anchors.append(f"*Gesture:* {entry.gesture}")
        if entry.diagram:
            anchors.append(f"[diagram](static/{entry.diagram})")
        anchor_text = " · ".join(anchors)
        lines.append(f"- **{entry.lemma}** *({entry.pos})* — {anchor_text} — Beispiel: _{entry.example}_")
    lines.append("")

    for layer, bucket in grouped.items():
        if layer == 0:
            continue
        lines.extend([f"## Layer {layer}", ""])
        for entry in bucket:
            lines.append(f"- **{entry.lemma}** *({entry.pos})* — {entry.definition}")
        lines.append("")

    return "\n".join(lines)


def render_json(entries: Sequence[Entry]) -> str:
    """Render all dictionary entries and layer counts as formatted JSON."""
    grouped = _by_layer(entries)
    payload = {
        "version": 1,
        "total_entries": len(entries),
        "layer_counts": {str(layer): len(bucket) for layer, bucket in grouped.items()},
        "entries": [
            entry.model_dump(exclude_none=True)
            for layer in grouped
            for entry in grouped[layer]
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def export_dictionary(
    dict_path: Path,
    *,
    markdown_out: Path,
    json_out: Path,
    static_dir: Path | None = None,
) -> int:
    """Load, validate, and export dictionary.yaml to Markdown and JSON."""
    entries = load_entries(dict_path)
    validate_dictionary(entries, static_dir=static_dir)
    markdown_out.write_text(render_markdown(entries), encoding="utf-8")
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(render_json(entries), encoding="utf-8")
    return len(entries)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export Simple German Dictionary to Markdown and JSON")
    parser.add_argument("--input", type=Path, default=Path("data/dictionary.yaml"))
    parser.add_argument("--markdown", type=Path, default=Path("DICTIONARY.md"))
    parser.add_argument("--json", type=Path, default=Path("data/dictionary.json"))
    parser.add_argument("--static", type=Path, default=Path("static"))
    args = parser.parse_args(argv)
    count = export_dictionary(
        args.input,
        markdown_out=args.markdown,
        json_out=args.json,
        static_dir=args.static if args.static.is_dir() else None,
    )
    print(f"exported {count} entries -> {args.markdown}, {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
