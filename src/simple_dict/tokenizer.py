"""German word tokenizer and explicit disambiguation tag parser."""
from __future__ import annotations

import re
from dataclasses import dataclass

from simple_dict.exceptions import SchemaValidationError

_WORD = r"[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*"
_TOKEN_SCAN_RE = re.compile(
    rf"(?P<tag>\[(?P<tag_surface>{_WORD})\|(?P<tag_id>[A-Za-z0-9_]+)\])"
    rf"|(?P<word>{_WORD})"
    rf"|(?P<digit>\d+)"
    rf"|(?P<bracket>[\[\]])"
)


@dataclass(frozen=True)
class Token:
    """A single token span extracted from definition or example text."""

    surface: str
    explicit_lemma_id: str | None
    start: int
    end: int
    is_word: bool


def tokenize(text: str) -> list[Token]:
    """Scan text into word and non-word tokens, supporting [surface|lemma_id] tags."""
    tokens: list[Token] = []
    pos = 0
    for match in _TOKEN_SCAN_RE.finditer(text):
        start, end = match.span()
        if start > pos:
            tokens.append(
                Token(
                    surface=text[pos:start],
                    explicit_lemma_id=None,
                    start=pos,
                    end=start,
                    is_word=False,
                )
            )
        kind = match.lastgroup
        if kind == "digit":
            raise SchemaValidationError(f"Bare digit token not allowed in text: {match.group(0)!r}")
        if kind == "bracket":
            raise SchemaValidationError(f"Malformed disambiguation bracket near offset {start}")
        if kind == "tag":
            tokens.append(
                Token(
                    surface=match.group("tag_surface"),
                    explicit_lemma_id=match.group("tag_id"),
                    start=start,
                    end=end,
                    is_word=True,
                )
            )
        else:
            tokens.append(
                Token(
                    surface=match.group("word"),
                    explicit_lemma_id=None,
                    start=start,
                    end=end,
                    is_word=True,
                )
            )
        pos = end

    if pos < len(text):
        tokens.append(
            Token(
                surface=text[pos:],
                explicit_lemma_id=None,
                start=pos,
                end=len(text),
                is_word=False,
            )
        )
    return tokens


def extract_word_tokens(text: str) -> list[Token]:
    """Return only word tokens from text."""
    return [token for token in tokenize(text) if token.is_word]
