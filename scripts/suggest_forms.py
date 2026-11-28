#!/usr/bin/env python3
"""Optional authoring helper using simplemma to group German surface tokens."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import simplemma


def suggest_lemmas(tokens: list[str]) -> dict[str, list[str]]:
    """Group raw surface tokens by simplemma German lemma."""
    groups: dict[str, list[str]] = {}
    for tok in tokens:
        lemma = simplemma.lemmatize(tok, lang="de")
        groups.setdefault(lemma, []).append(tok)
    return groups


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/source_top500.json")
    raw = [item["token"] for item in json.loads(src.read_text(encoding="utf-8"))]
    print(json.dumps(suggest_lemmas(raw), ensure_ascii=False, indent=2))
