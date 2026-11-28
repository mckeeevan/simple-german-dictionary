"""Tests for scripts/export_dictionary.py and exported artifacts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from simple_dict.loader import load_entries
from simple_dict.models import Entry

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))
import export_dictionary  # noqa: E402


def _sample_entries() -> list[Entry]:
    return [
        Entry(
            id="haus",
            lemma="Haus",
            pos="noun",
            layer=0,
            kind="seed",
            forms=["Haus"],
            emoji="🏠",
            diagram="diagrams/haus.svg",
            example="Das Haus ist groß.",
        ),
        Entry(
            id="ort",
            lemma="Ort",
            pos="noun",
            layer=1,
            kind="defined",
            forms=["Ort"],
            definition="ein Haus",
        ),
    ]


def test_render_markdown_and_json() -> None:
    entries = _sample_entries()
    md = export_dictionary.render_markdown(entries)
    assert "# Simple German Dictionary" in md
    assert "## Layer 0 — Seed Words" in md
    assert "**Haus** *(noun)* — 🏠 · [diagram](static/diagrams/haus.svg) — Beispiel: _Das Haus ist groß._" in md
    assert "## Layer 1" in md
    assert "**Ort** *(noun)* — ein Haus" in md

    data = json.loads(export_dictionary.render_json(entries))
    assert data["total_entries"] == 2
    assert data["layer_counts"] == {"0": 1, "1": 1}
    assert [item["id"] for item in data["entries"]] == ["haus", "ort"]


def test_exported_files_match_dictionary_yaml() -> None:
    entries = load_entries(ROOT_DIR / "data" / "dictionary.yaml")
    md_path = ROOT_DIR / "DICTIONARY.md"
    json_path = ROOT_DIR / "data" / "dictionary.json"
    assert md_path.is_file()
    assert json_path.is_file()

    md_text = md_path.read_text(encoding="utf-8")
    assert f"**{len(entries)}**" in md_text
    assert "## Layer 4" in md_text

    exported = json.loads(json_path.read_text(encoding="utf-8"))
    assert exported["total_entries"] == len(entries)
    assert {item["id"] for item in exported["entries"]} == {e.id for e in entries}
