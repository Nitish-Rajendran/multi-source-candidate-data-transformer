"""
Canonical JSON schema definition and validation helpers.

The canonical schema is the single source of truth for the shape of
a fully-processed candidate record.  Every field listed here must
appear in the output (possibly as ``null`` or empty) — the validator
distinguishes between "legitimately empty" and "missing".
"""

from __future__ import annotations

from typing import Any


# ---------------------------------------------------------------------------
# Schema definition
# ---------------------------------------------------------------------------

CANONICAL_SCHEMA: dict[str, Any] = {
    "candidate_id": {"type": "string", "required": True},
    "full_name": {"type": "string", "required": True},
    "emails": {"type": "string[]", "required": False},
    "phones": {"type": "string[]", "required": False},
    "location": {
        "type": "object",
        "required": False,
        "properties": {
            "city": {"type": "string|null"},
            "region": {"type": "string|null"},
            "country": {"type": "string|null"},
        },
    },
    "links": {
        "type": "object",
        "required": False,
        "properties": {
            "linkedin": {"type": "string|null"},
            "github": {"type": "string|null"},
            "portfolio": {"type": "string|null"},
            "other": {"type": "string[]"},
        },
    },
    "headline": {"type": "string|null", "required": False},
    "years_experience": {"type": "number|null", "required": False},
    "skills": {
        "type": "array",
        "required": False,
        "items": {
            "name": {"type": "string"},
            "confidence": {"type": "number"},
            "sources": {"type": "string[]"},
        },
    },
    "experience": {
        "type": "array",
        "required": False,
        "items": {
            "company": {"type": "string"},
            "title": {"type": "string"},
            "start": {"type": "string|null"},
            "end": {"type": "string|null"},
            "summary": {"type": "string|null"},
        },
    },
    "education": {
        "type": "array",
        "required": False,
        "items": {
            "institution": {"type": "string"},
            "degree": {"type": "string|null"},
            "field": {"type": "string|null"},
            "end_year": {"type": "number|null"},
        },
    },
    "provenance": {
        "type": "array",
        "required": True,
        "items": {
            "field": {"type": "string"},
            "source": {"type": "string"},
            "method": {"type": "string"},
            "claim_confidence": {"type": "number"},
            "raw_value": {"type": "string"},
            "normalized_value": {"type": "any"},
        },
    },
    "overall_confidence": {"type": "number", "required": True},
}

# All top-level keys that must exist in a valid canonical record
REQUIRED_KEYS = {k for k, v in CANONICAL_SCHEMA.items() if v.get("required")}
ALL_KEYS = set(CANONICAL_SCHEMA.keys())


def empty_canonical() -> dict:
    """Return a skeleton canonical record with all keys present but empty."""
    return {
        "candidate_id": "",
        "full_name": "",
        "emails": [],
        "phones": [],
        "location": {"city": None, "region": None, "country": None},
        "links": {
            "linkedin": None,
            "github": None,
            "portfolio": None,
            "other": [],
        },
        "headline": None,
        "years_experience": None,
        "skills": [],
        "experience": [],
        "education": [],
        "provenance": [],
        "overall_confidence": 0.0,
    }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_canonical(record: dict) -> list[str]:
    """Validate a canonical record against the schema.

    Returns a list of human-readable error strings.  An empty list means
    the record is valid.
    """
    errors: list[str] = []

    # 1. Check all required keys are present
    for key in REQUIRED_KEYS:
        if key not in record:
            errors.append(f"Missing required field: {key}")

    # 2. Type checks for top-level fields
    if "candidate_id" in record and not isinstance(record["candidate_id"], str):
        errors.append("candidate_id must be a string")

    if "full_name" in record and not isinstance(record["full_name"], str):
        errors.append("full_name must be a string")

    if "emails" in record and not isinstance(record["emails"], list):
        errors.append("emails must be an array")

    if "phones" in record and not isinstance(record["phones"], list):
        errors.append("phones must be an array")

    if "location" in record:
        loc = record["location"]
        if not isinstance(loc, dict):
            errors.append("location must be an object")
        else:
            for k in ("city", "region", "country"):
                if k in loc and loc[k] is not None and not isinstance(loc[k], str):
                    errors.append(f"location.{k} must be a string or null")

    if "links" in record:
        links = record["links"]
        if not isinstance(links, dict):
            errors.append("links must be an object")

    if "skills" in record:
        if not isinstance(record["skills"], list):
            errors.append("skills must be an array")
        else:
            for i, s in enumerate(record["skills"]):
                if not isinstance(s, dict):
                    errors.append(f"skills[{i}] must be an object")
                elif "name" not in s:
                    errors.append(f"skills[{i}] missing required 'name'")

    if "experience" in record:
        if not isinstance(record["experience"], list):
            errors.append("experience must be an array")
        else:
            for i, e in enumerate(record["experience"]):
                if not isinstance(e, dict):
                    errors.append(f"experience[{i}] must be an object")

    if "education" in record:
        if not isinstance(record["education"], list):
            errors.append("education must be an array")
        else:
            for i, ed in enumerate(record["education"]):
                if not isinstance(ed, dict):
                    errors.append(f"education[{i}] must be an object")

    if "provenance" in record:
        if not isinstance(record["provenance"], list):
            errors.append("provenance must be an array")

    if "overall_confidence" in record:
        if not isinstance(record["overall_confidence"], (int, float)):
            errors.append("overall_confidence must be a number")

    return errors


def validate_projected(record: dict, config: dict) -> list[str]:
    """Validate a projected record against a runtime config.

    Checks that every ``required: true`` field in the config is present
    (and non-null unless the config's ``on_missing`` allows it).

    Returns a list of human-readable error strings.
    """
    errors: list[str] = []
    on_missing = config.get("on_missing", "null")

    for field_spec in config.get("fields", []):
        path = field_spec["path"]
        required = field_spec.get("required", False)

        # Resolve dot-notation path
        value = _resolve_path(record, path)

        if required and value is None and on_missing == "error":
            errors.append(f"Required field missing: {path}")

    return errors


def _resolve_path(record: dict, path: str) -> Any:
    """Walk a dot-notation path into a nested dict, returning ``None``
    if any segment is missing."""
    parts = path.split(".")
    current: Any = record
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current
