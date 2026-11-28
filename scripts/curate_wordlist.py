#!/usr/bin/env python3
"""Offline German frequency export and core word list curation helpers."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path

import yaml

_VALID_WORD_RE = re.compile(r"^[A-Za-zÄÖÜäöüß]{2,}$")
_DROP_ABBREVS = {"zb", "z.b.", "bzw", "bzw.", "etc", "etc.", "ca", "ca.", "usw", "usw."}


def filter_raw_tokens(tokens: Sequence[str]) -> list[str]:
    """Filter bare digits, single-letter noise, and common abbreviations from raw tokens."""
    kept: list[str] = []
    for raw in tokens:
        tok = raw.strip()
        if not tok:
            continue
        low = tok.lower()
        if low in _DROP_ABBREVS or "." in tok:
            continue
        if not _VALID_WORD_RE.match(tok):
            continue
        kept.append(tok)
    return kept


def load_wordlist(path: Path) -> list[dict]:
    """Load the curated core word list from YAML."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        entries = data.get("entries", [])
    elif isinstance(data, list):
        entries = data
    else:
        raise ValueError(f"{path}: expected mapping with 'entries' or list")
    if not isinstance(entries, list):
        raise ValueError(f"{path}: entries must be a list")
    return entries


def export_top500(out_path: Path, count: int = 500) -> list[dict]:
    """Export the top German frequency tokens via wordfreq to JSON."""
    from wordfreq import top_n_list, zipf_frequency

    tokens = top_n_list("de", count, wordlist="best")
    items = [
        {
            "rank": idx,
            "token": tok,
            "zipf": round(float(zipf_frequency(tok, "de", wordlist="best")), 3),
        }
        for idx, tok in enumerate(tokens, start=1)
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return items


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export and inspect German frequency tokens")
    parser.add_argument("--export", type=Path, help="Output JSON path for top-500 export")
    parser.add_argument("--count", type=int, default=500, help="Number of tokens to export")
    args = parser.parse_args(argv)
    if args.export:
        items = export_top500(args.export, count=args.count)
        print(f"exported {len(items)} tokens -> {args.export}")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
