"""
Stage 5 — Build Canonical: assemble winning values into the fixed schema.

This is where:
- ``candidate_id`` is computed as ``SHA256(normalized_primary_email + "|" + normalized_full_name)``
- ``"Present"`` resolves to the run's UTC timestamp
- ``years_experience`` is computed by flattening overlapping experience intervals
- ``overall_confidence`` = mean of claim_confidence across populated fields only
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from .models import Claim, FieldResolution
from .normalize.dates import is_present_sentinel
from .schema import empty_canonical


def build_canonical(
    resolutions: dict[str, FieldResolution],
    run_timestamp: str | None = None,
) -> dict:
    """Assemble a canonical record from arbitration results.

    Args:
        resolutions: Field resolutions from Stage 4 (Arbitrate).
        run_timestamp: Override for the UTC timestamp used to resolve
                       ``"Present"``.  Defaults to ``now(UTC)``.

    Returns:
        A canonical record dict conforming to the schema in §6.
    """
    if run_timestamp is None:
        run_timestamp = datetime.now(timezone.utc).strftime("%Y-%m")

    record = empty_canonical()

    # --- Singular fields --------------------------------------------------
    record["full_name"] = _get_winner(resolutions, "full_name", "") or ""
    record["headline"] = _get_winner(resolutions, "headline")

    # --- Union fields: emails, phones -------------------------------------
    record["emails"] = _get_winner(resolutions, "email", []) or []
    record["phones"] = _get_winner(resolutions, "phone", []) or []

    # --- Location ---------------------------------------------------------
    loc = _get_winner(resolutions, "location")
    if isinstance(loc, dict):
        record["location"] = {
            "city": loc.get("city"),
            "region": loc.get("region"),
            "country": loc.get("country"),
        }
    else:
        # Try to assemble from separate location_* claims
        city = _get_winner(resolutions, "location_city")
        country = _get_winner(resolutions, "location_country")
        record["location"] = {
            "city": city,
            "region": None,
            "country": country,
        }

    # --- Links ------------------------------------------------------------
    linkedin_list = _get_winner(resolutions, "linkedin", [])
    github_list = _get_winner(resolutions, "github", [])

    record["links"] = {
        "linkedin": linkedin_list[0] if isinstance(linkedin_list, list) and linkedin_list else
                    (linkedin_list if isinstance(linkedin_list, str) else None),
        "github": github_list[0] if isinstance(github_list, list) and github_list else
                  (github_list if isinstance(github_list, str) else None),
        "portfolio": None,
        "other": [],
    }

    # --- Skills -----------------------------------------------------------
    skill_resolution = resolutions.get("skill")
    if skill_resolution and isinstance(skill_resolution.winner_value, list):
        record["skills"] = skill_resolution.winner_value
    else:
        record["skills"] = []

    # --- Experience -------------------------------------------------------
    exp_resolution = resolutions.get("experience")
    if exp_resolution and isinstance(exp_resolution.winner_value, list):
        experience_entries = []
        for entry in exp_resolution.winner_value:
            if isinstance(entry, dict):
                # Resolve "Present" sentinel
                end_val = entry.get("end")
                if is_present_sentinel(end_val):
                    end_val = run_timestamp

                experience_entries.append({
                    "company": entry.get("company", ""),
                    "title": entry.get("title", ""),
                    "start": entry.get("start"),
                    "end": end_val,
                    "summary": entry.get("summary"),
                })
        record["experience"] = experience_entries
    else:
        record["experience"] = []

    # --- Education --------------------------------------------------------
    edu_resolution = resolutions.get("education_degree")
    if edu_resolution:
        # Parse education entries from claims
        record["education"] = _build_education(resolutions)
    else:
        record["education"] = []

    # --- Years experience (computed from flattened intervals) --------------
    record["years_experience"] = _compute_years_experience(
        record["experience"], run_timestamp
    )

    # --- Provenance -------------------------------------------------------
    provenance = _build_provenance(resolutions)
    record["provenance"] = provenance

    # --- Overall confidence -----------------------------------------------
    record["overall_confidence"] = _compute_overall_confidence(resolutions)

    # --- Candidate ID (must be last, after name and email are set) --------
    primary_email = record["emails"][0] if record["emails"] else ""
    full_name = record["full_name"] or ""
    record["candidate_id"] = _compute_candidate_id(primary_email, full_name)

    return record


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _get_winner(
    resolutions: dict[str, FieldResolution],
    field: str,
    default: any = None,
) -> any:
    """Extract the winning value for a field from resolutions."""
    resolution = resolutions.get(field)
    if resolution is None:
        return default
    if resolution.winner_value is None:
        return default
    return resolution.winner_value


def _compute_candidate_id(email: str, full_name: str) -> str:
    """SHA256(lowercase(normalized_primary_email) + "|" + lowercase(normalized_full_name))."""
    key = f"{email.lower()}|{full_name.lower()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _compute_years_experience(
    experience: list[dict], run_timestamp: str
) -> float | None:
    """Compute total years by flattening overlapping intervals.

    Concurrent roles are not double-counted.
    """
    if not experience:
        return None

    intervals: list[tuple[int, int]] = []

    for entry in experience:
        start_str = entry.get("start")
        end_str = entry.get("end")

        if not start_str:
            continue

        start_months = _ym_to_months(start_str)
        if start_months is None:
            continue

        if not end_str or is_present_sentinel(end_str):
            end_months = _ym_to_months(run_timestamp)
        else:
            end_months = _ym_to_months(end_str)

        if end_months is None:
            continue

        if end_months < start_months:
            continue  # invalid interval

        intervals.append((start_months, end_months))

    if not intervals:
        return None

    # Flatten overlapping intervals
    intervals.sort()
    merged: list[tuple[int, int]] = [intervals[0]]
    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))

    total_months = sum(end - start for start, end in merged)
    return round(total_months / 12, 1)


def _ym_to_months(ym: str) -> int | None:
    """Convert ``YYYY-MM`` to total months since epoch."""
    if not ym or is_present_sentinel(ym):
        return None
    try:
        parts = ym.split("-")
        return int(parts[0]) * 12 + int(parts[1])
    except (ValueError, IndexError):
        return None


def _build_education(resolutions: dict[str, FieldResolution]) -> list[dict]:
    """Build education entries from education-related resolutions."""
    entries: list[dict] = []

    degree_resolution = resolutions.get("education_degree")
    if degree_resolution and degree_resolution.claims:
        for claim in degree_resolution.claims:
            if claim.normalized_value:
                # Try to parse degree info from the raw text
                entry = _parse_education_entry(claim.normalized_value)
                if entry:
                    entries.append(entry)

    # Deduplicate by institution name
    seen: set[str] = set()
    unique: list[dict] = []
    for entry in entries:
        key = (entry.get("institution", "").lower(), entry.get("degree", "").lower())
        if key not in seen:
            seen.add(key)
            unique.append(entry)

    return unique


def _parse_education_entry(text: str) -> dict | None:
    """Parse an education claim text into structured fields."""
    import re

    entry: dict = {
        "institution": "",
        "degree": None,
        "field": None,
        "end_year": None,
    }

    # Extract degree
    degree_match = re.search(
        r"(B\.?Tech|B\.?S\.?c?|M\.?Tech|M\.?S\.?c?|B\.?E\.?|M\.?E\.?|MBA|Ph\.?D\.?"
        r"|Bachelor|Master|Diploma|Associate|B\.?A\.?|M\.?A\.?)",
        text, re.IGNORECASE,
    )
    if degree_match:
        entry["degree"] = degree_match.group()

    # Extract field of study (text after degree, before year)
    if degree_match:
        after_degree = text[degree_match.end():]
        # Look for "in X" or "— X" pattern
        field_match = re.match(r"\s*[-–—in]+\s*(.+?)(?:\s+\d{4}|$)", after_degree)
        if field_match:
            entry["field"] = field_match.group(1).strip()

    # Extract year
    year_match = re.search(r"\b(20\d{2}|19\d{2})\b", text)
    if year_match:
        entry["end_year"] = int(year_match.group())

    # Extract institution (whatever's left after removing degree and year)
    remaining = text
    if degree_match:
        remaining = remaining[:degree_match.start()] + remaining[degree_match.end():]
    remaining = re.sub(r"\b(20\d{2}|19\d{2})\b", "", remaining)
    remaining = re.sub(r"[-–—]+", " ", remaining).strip()
    remaining = re.sub(r"\s+", " ", remaining).strip()
    if remaining:
        entry["institution"] = remaining

    return entry if entry["institution"] or entry["degree"] else None


def _build_provenance(resolutions: dict[str, FieldResolution]) -> list[dict]:
    """Build the full provenance array from all resolutions."""
    provenance: list[dict] = []

    for field_name, resolution in resolutions.items():
        for claim in resolution.claims:
            provenance.append({
                "field": field_name,
                "source": claim.source,
                "method": claim.method,
                "claim_confidence": round(claim.claim_confidence, 4),
                "raw_value": claim.raw_value,
                "normalized_value": claim.normalized_value,
            })

    # Sort by field, then by confidence descending
    provenance.sort(key=lambda p: (p["field"], -p["claim_confidence"]))

    return provenance


def _compute_overall_confidence(
    resolutions: dict[str, FieldResolution],
) -> float:
    """Mean of claim_confidence across populated fields only.

    Null/empty fields are excluded from the mean, not zeroed.
    """
    confidences: list[float] = []

    for field_name, resolution in resolutions.items():
        if resolution.winner_value is not None:
            # For union fields, use the max confidence
            if resolution.resolution == "union" and resolution.claims:
                confidences.append(max(c.claim_confidence for c in resolution.claims))
            elif resolution.claims:
                # For singular fields, use the winner's confidence
                valid_claims = [c for c in resolution.claims if c.claim_confidence > 0]
                if valid_claims:
                    confidences.append(valid_claims[0].claim_confidence)

    if not confidences:
        return 0.0

    return round(sum(confidences) / len(confidences), 4)
