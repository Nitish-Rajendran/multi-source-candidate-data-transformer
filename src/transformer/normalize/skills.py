"""
Normalize — skills normalization.

Maps skill names through a static alias table
(``skill_alias_table.json``).  Unmapped strings pass through unchanged
but are flagged with ``is_canonical: False`` for confidence scoring.
"""

from __future__ import annotations

import json
from pathlib import Path


# Load alias table once at import time (small file, ~130 entries)
_ALIAS_TABLE_PATH = Path(__file__).parent / "skill_alias_table.json"
_ALIAS_TABLE: dict[str, str] = {}

if _ALIAS_TABLE_PATH.exists():
    with open(_ALIAS_TABLE_PATH, "r", encoding="utf-8") as f:
        _ALIAS_TABLE = json.load(f)

# Build a case-insensitive lookup
_ALIAS_LOOKUP: dict[str, str] = {k.lower(): v for k, v in _ALIAS_TABLE.items()}


def normalize_skill(raw: str) -> tuple[str, bool]:
    """Normalize a skill name via the alias table.

    Args:
        raw: The raw skill string (e.g. ``"JS"``, ``"React.js"``).

    Returns:
        Tuple of ``(canonical_name, is_canonical)``.
        ``is_canonical`` is ``True`` if the alias table resolved
        the input, ``False`` if the raw string passed through.
    """
    if not raw or not raw.strip():
        return raw, False

    cleaned = raw.strip()

    # Direct lookup (case-insensitive)
    canonical = _ALIAS_LOOKUP.get(cleaned.lower())
    if canonical:
        return canonical, True

    # No alias found — pass through the cleaned value
    return cleaned, False


def get_alias_table() -> dict[str, str]:
    """Return a copy of the loaded alias table (for testing)."""
    return dict(_ALIAS_TABLE)
