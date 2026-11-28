"""Tests for simple_dict.tokenizer."""
from __future__ import annotations

import pytest

from simple_dict.exceptions import SchemaValidationError
from simple_dict.tokenizer import extract_word_tokens, tokenize


def test_tokenize_preserves_non_word_spans_and_german_chars() -> None:
    text = "Große Häuser, Öl-Lampe!"
    tokens = tokenize(text)
    assert "".join(t.surface for t in tokens) == text
    words = [t for t in tokens if t.is_word]
    assert [w.surface for w in words] == ["Große", "Häuser", "Öl-Lampe"]
    assert all(w.explicit_lemma_id is None for w in words)
    assert text[words[1].start:words[1].end] == "Häuser"


def test_tokenize_multi_hyphen_compound_and_extract_words() -> None:
    words = extract_word_tokens("Er geht hin-und-her.")
    assert [w.surface for w in words] == ["Er", "geht", "hin-und-her"]


def test_tokenize_disambiguation_tag() -> None:
    tokens = tokenize("Das [sein|sein_verb] ist gut.")
    words = [t for t in tokens if t.is_word]
    assert [(w.surface, w.explicit_lemma_id) for w in words] == [
        ("Das", None),
        ("sein", "sein_verb"),
        ("ist", None),
        ("gut", None),
    ]


def test_tokenize_rejects_bare_digits() -> None:
    with pytest.raises(SchemaValidationError):
        tokenize("Es gibt 2 Häuser.")


@pytest.mark.parametrize("bad_text", ["[unclosed", "[|sein_verb]", "[sein|]", "[]", "[a b|id]"])
def test_tokenize_rejects_malformed_brackets(bad_text: str) -> None:
    with pytest.raises(SchemaValidationError):
        tokenize(f"Das ist {bad_text}.")
