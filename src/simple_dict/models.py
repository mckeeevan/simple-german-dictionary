"""Pydantic entry schema and frozen index for the Simple German Dictionary."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PartOfSpeech = Literal[
    "noun",
    "verb",
    "adj",
    "adv",
    "prep",
    "conj",
    "pron",
    "det",
    "part",
    "num",
]

_DIAGRAM_RE = re.compile(r"^diagrams/[A-Za-z0-9][A-Za-z0-9._-]*\.svg$")


def _has_text(value: str | None) -> bool:
    return bool(value is not None and value.strip())


class Entry(BaseModel):
    """A single seed or layered-definition entry in the dictionary."""

    model_config = ConfigDict(frozen=True)

    id: str
    lemma: str
    pos: PartOfSpeech
    layer: int = Field(ge=0)
    kind: Literal["seed", "defined"]
    forms: list[str]
    freq_rank: int | None = None
    definition: str | None = None
    example: str | None = None
    emoji: str | None = None
    diagram: str | None = None
    gesture: str | None = None

    @model_validator(mode="after")
    def _validate_entry_rules(self) -> Entry:
        if not _has_text(self.id):
            raise ValueError("id must be non-empty")
        if not _has_text(self.lemma):
            raise ValueError("lemma must be non-empty")
        if not self.forms or any(not _has_text(f) for f in self.forms):
            raise ValueError("forms must be a non-empty list of non-empty strings")
        if self.lemma not in self.forms:
            raise ValueError("forms must include lemma")

        if self.diagram is not None and not _DIAGRAM_RE.match(self.diagram):
            raise ValueError("diagram must be a relative path matching diagrams/<name>.svg")

        if self.kind == "seed":
            if self.layer != 0:
                raise ValueError("seed entries must have layer == 0")
            if self.definition is not None:
                raise ValueError("seed entries must not have a text definition")
            if not _has_text(self.example):
                raise ValueError("seed entries require a non-empty example")
            if not any(_has_text(a) for a in (self.emoji, self.diagram, self.gesture)):
                raise ValueError("seed entries require at least one of emoji, diagram, or gesture")
        else:
            if self.layer < 1:
                raise ValueError("defined entries must have layer >= 1")
            if not _has_text(self.definition):
                raise ValueError("defined entries require a non-empty definition")
        return self


@dataclass(frozen=True)
class DictionaryIndex:
    """Immutable indexed view of validated dictionary entries."""

    entries_by_id: dict[str, Entry]
    surface_to_lemmas: dict[str, frozenset[str]]
    layers: dict[int, tuple[Entry, ...]]
