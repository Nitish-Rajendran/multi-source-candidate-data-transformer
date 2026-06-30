"""
Shared fixtures for candidate-transformer tests.

Provides helper factories for Claim and FieldResolution objects used
across multiple test modules.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.transformer.models import Claim, FieldResolution


# ---------------------------------------------------------------------------
# Project root (resolves to candidate-tracker/)
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Claim factory
# ---------------------------------------------------------------------------

def make_claim(
    field: str = "full_name",
    raw_value: str = "test",
    source: str = "csv",
    method: str = "structured_field",
    location: str = "",
    normalized_value: object = None,
    claim_confidence: float = 0.0,
) -> Claim:
    """Create a ``Claim`` with sensible defaults for testing."""
    return Claim(
        field=field,
        raw_value=raw_value,
        source=source,
        method=method,
        location=location,
        normalized_value=normalized_value,
        claim_confidence=claim_confidence,
    )


def make_resolution(
    field: str,
    winner_value: object = None,
    claims: list[Claim] | None = None,
    resolution: str = "highest_confidence",
) -> FieldResolution:
    """Create a ``FieldResolution`` with sensible defaults for testing."""
    return FieldResolution(
        field=field,
        winner_value=winner_value,
        claims=claims or [],
        resolution=resolution,
    )
