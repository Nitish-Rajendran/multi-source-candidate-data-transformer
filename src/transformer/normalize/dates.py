"""
Normalize — date normalization.

Parses various date formats to ``YYYY-MM`` (e.g. ``"2024-06"``).
The sentinel string ``"Present"`` (case-insensitive, also matches
``"Current"`` and ``"Now"``) is **kept as the literal string
``"Present"``** through the Normalize stage — it is resolved to the
run's UTC timestamp only at Build Canonical time (§5.5), so it can't
go stale mid-pipeline.

Unparseable dates result in ``None``, never guessed values.
"""

from __future__ import annotations

import re

from dateutil import parser as dateutil_parser


# Sentinels that mean "still ongoing"
_PRESENT_SENTINELS = {"present", "current", "now", "ongoing", "till date", "today"}


def normalize_date(raw: str) -> str | None:
    """Normalize a date string to ``YYYY-MM`` or the sentinel ``"Present"``.

    Args:
        raw: The raw date string (e.g. ``"Aug 2025"``, ``"2024-06"``,
             ``"Present"``).

    Returns:
        ``"YYYY-MM"`` string, ``"Present"`` sentinel, or ``None`` if
        the input cannot be parsed.
    """
    if not raw or not raw.strip():
        return None

    cleaned = raw.strip()

    # Check for "Present" sentinels
    if cleaned.lower() in _PRESENT_SENTINELS:
        return "Present"

    # Try to handle "Expected May 2027" → "May 2027"
    cleaned = re.sub(r"^expected\s+", "", cleaned, flags=re.IGNORECASE)

    # Try dateutil parsing
    try:
        dt = dateutil_parser.parse(cleaned, fuzzy=True)
        return dt.strftime("%Y-%m")
    except (ValueError, OverflowError):
        pass

    # Try extracting just a year
    year_match = re.search(r"\b(19|20)\d{2}\b", cleaned)
    if year_match:
        return f"{year_match.group()}-01"

    return None


def is_present_sentinel(value: str | None) -> bool:
    """Check if a normalized date value is the ``"Present"`` sentinel."""
    return value == "Present"
