"""Domain exceptions for the Simple German Dictionary."""
from __future__ import annotations


class DictionaryError(Exception):
    """Base exception for dictionary loading, validation, and lookup errors."""


class SchemaValidationError(DictionaryError):
    """Raised when YAML structure, entry fields, or token markup are invalid."""


class OutOfCoreTokenError(DictionaryError):
    """Raised when a definition uses a word outside the core vocabulary."""


class LayerViolationError(DictionaryError):
    """Raised when a definition references a word at the same or a higher layer."""


class CycleError(DictionaryError):
    """Raised when definition dependencies form a cycle."""


class EntryNotFoundError(DictionaryError):
    """Raised when a requested dictionary entry ID does not exist."""
