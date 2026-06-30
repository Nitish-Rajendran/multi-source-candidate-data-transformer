"""
Normalize — name normalization.

Handles comma-inversion correction (``"Doe, Jane"`` → ``"Jane Doe"``),
title-case normalization, and whitespace cleanup.  This runs **before
arbitration** so that two claims referring to the same person compare
equal and the second source contributes a corroboration bonus instead
of looking like a conflicting third name.
"""

from __future__ import annotations

import re


def normalize_name(raw: str) -> str | None:
    """Normalize a person's full name.

    1. Trim and collapse multi-spaces.
    2. Correct comma-inversion (``"Doe, Jane"`` → ``"Jane Doe"``).
    3. Title-case each word.

    Returns ``None`` only if the input is empty/whitespace-only.
    """
    if not raw or not raw.strip():
        return None

    name = raw.strip()

    # Collapse multiple spaces / tabs
    name = re.sub(r"\s+", " ", name)

    # Comma-inversion: "Last, First" or "Last, First Middle"
    if "," in name:
        parts = [p.strip() for p in name.split(",", maxsplit=1)]
        if len(parts) == 2 and parts[0] and parts[1]:
            # Swap: "Doe, Jane" → "Jane Doe"
            name = f"{parts[1]} {parts[0]}"

    # Title-case (handles "jane doe" → "Jane Doe")
    # Preserve existing uppercase if the name is already well-formed
    # Only title-case if the name appears to be all-lower or all-upper
    if name == name.lower() or name == name.upper():
        name = name.title()

    return name.strip()
