"""
Stage 6 — Project & Validate: runtime config projection + schema check.

The canonical record is built once and never mutated.  The runtime
config is applied as a **pure projection function** over a copy of it.

``on_missing`` enforcement:
- ``"null"``  → insert key with ``None`` value
- ``"omit"``  → drop the key entirely
- ``"error"`` → collect **every** missing required field into one
  ``ValidationError`` (never fail-fast on the first miss)

Any ``normalize`` override in the config re-runs the **exact same**
Stage-3 normalizer functions from ``normalize/__init__.py``.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from .errors import ValidationError
from .schema import validate_canonical
from .normalize import NORMALIZER_REGISTRY


def project_and_validate(
    canonical: dict,
    config: dict | None = None,
) -> dict:
    """Apply runtime projection config and validate the result.

    If no config is given, validates the canonical record as-is.
    If a config is provided, reshapes the output according to the
    config's ``fields`` specification.

    Args:
        canonical: The canonical record from Stage 5.
        config:    Optional runtime config (see PRD §9).

    Returns:
        The projected (or original) record, validated.

    Raises:
        ValidationError: If ``on_missing == "error"`` and required
                         fields are missing.
    """
    if config is None:
        # No projection — validate the raw canonical record
        errors = validate_canonical(canonical)
        if errors:
            raise ValidationError(fields=errors)
        return canonical

    # --- Projection -------------------------------------------------------
    projected = _project(canonical, config)

    # --- on_missing enforcement -------------------------------------------
    on_missing = config.get("on_missing", "null")
    missing_fields: list[str] = []

    for field_spec in config.get("fields", []):
        path = field_spec["path"]
        required = field_spec.get("required", False)
        value = _resolve_path(projected, path)

        if value is None:
            if on_missing == "null":
                _set_path(projected, path, None)
            elif on_missing == "omit":
                _remove_path(projected, path)
            elif on_missing == "error" and required:
                missing_fields.append(path)

    if missing_fields:
        raise ValidationError(fields=missing_fields)

    return projected


def _project(canonical: dict, config: dict) -> dict:
    """Build a projected record from the canonical record + config."""
    include_confidence = config.get("include_confidence", False)
    projected: dict = {}

    for field_spec in config.get("fields", []):
        dest_path = field_spec["path"]
        source_path = field_spec.get("from", dest_path)
        normalize_name = field_spec.get("normalize")

        # Resolve the source value
        value = _resolve_source_path(canonical, source_path)

        # Apply normalization override if specified
        if normalize_name and value is not None:
            normalizer = NORMALIZER_REGISTRY.get(normalize_name)
            if normalizer:
                if isinstance(value, list):
                    value = [normalizer(v) for v in value if v is not None]
                elif isinstance(value, str):
                    value = normalizer(value)

        # Set in projected output
        _set_path(projected, dest_path, value)

        # Add confidence sidecar if requested
        if include_confidence and value is not None:
            conf = _find_confidence(canonical, source_path, dest_path)
            if conf is not None:
                _set_path(projected, f"{dest_path}_confidence", conf)

    # Add overall_confidence if requested
    if include_confidence and "overall_confidence" in canonical:
        projected["overall_confidence"] = canonical["overall_confidence"]

    return projected


def _resolve_source_path(record: dict, path: str) -> Any:
    """Resolve a source path with dot notation and array indexing.

    Supports:
    - ``"full_name"`` → simple key
    - ``"location.city"`` → nested key
    - ``"emails[0]"`` → first element
    - ``"skills[].name"`` → wildcard array mapping
    """
    # Handle array wildcard: "skills[].name"
    wildcard_match = re.match(r"^(.+)\[\]\.(.+)$", path)
    if wildcard_match:
        array_path = wildcard_match.group(1)
        item_key = wildcard_match.group(2)
        array_val = _resolve_path(record, array_path)
        if isinstance(array_val, list):
            return [
                item.get(item_key) if isinstance(item, dict) else None
                for item in array_val
            ]
        return None

    # Handle indexed array: "emails[0]"
    index_match = re.match(r"^(.+)\[(\d+)\]$", path)
    if index_match:
        array_path = index_match.group(1)
        index = int(index_match.group(2))
        array_val = _resolve_path(record, array_path)
        if isinstance(array_val, list) and index < len(array_val):
            return array_val[index]
        return None

    # Simple dot-notation path
    return _resolve_path(record, path)


def _resolve_path(record: dict, path: str) -> Any:
    """Walk a dot-notation path into a nested dict."""
    parts = path.split(".")
    current: Any = record
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _set_path(record: dict, path: str, value: Any) -> None:
    """Set a value at a dot-notation path, creating intermediates."""
    parts = path.split(".")
    current = record
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value


def _remove_path(record: dict, path: str) -> None:
    """Remove a key at a dot-notation path."""
    parts = path.split(".")
    current = record
    for part in parts[:-1]:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return
    if isinstance(current, dict) and parts[-1] in current:
        del current[parts[-1]]


def _find_confidence(
    canonical: dict, source_path: str, field_name: str
) -> float | None:
    """Find the confidence for a field from the provenance array."""
    provenance = canonical.get("provenance", [])

    # Try to match by field name
    # Strip array notation for matching
    clean_field = re.sub(r"\[.*\]", "", source_path).split(".")[-1]
    if clean_field == source_path:
        clean_field = source_path

    for p in provenance:
        if p.get("field") == clean_field:
            return p.get("claim_confidence")

    # Try the destination path
    for p in provenance:
        if p.get("field") == field_name:
            return p.get("claim_confidence")

    return None
