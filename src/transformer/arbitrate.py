"""
Stage 4 — Arbitrate: confidence scoring and conflict resolution.

The **only** stage that compares claims across sources.  Implements
the confidence formula from §7 and merge/conflict resolution rules
from §8 of the PRD.

Confidence formula:
    claim_confidence = base_method_score × source_reliability_weight + corroboration_bonus
    Capped at 1.0.
"""

from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher
from typing import Any

from .models import Claim, FieldResolution


# ---------------------------------------------------------------------------
# Scoring constants (from PRD §7)
# ---------------------------------------------------------------------------

BASE_METHOD_SCORES: dict[str, float] = {
    "structured_field": 1.0,
    "regex": 0.85,
    "context_inference": 0.6,
}

SOURCE_RELIABILITY_WEIGHTS: dict[str, float] = {
    "csv": 1.0,
    "resume_pdf": 0.8,
    "resume_docx": 0.8,
}

CORROBORATION_BONUS = 0.15

# Experience merge threshold (PRD §8)
EXPERIENCE_COMPANY_MATCH_THRESHOLD = 0.85  # SequenceMatcher ratio


# ---------------------------------------------------------------------------
# Field classification (from PRD §8)
# ---------------------------------------------------------------------------

# Singular fields: highest confidence wins, ties → structured source
SINGULAR_FIELDS = {"full_name", "headline", "years_experience", "location"}

# Union fields: pool all, dedup normalized values
UNION_FIELDS = {"email", "phone", "linkedin", "github"}

# Skills: union of canonical names with individual confidence
SKILL_FIELD = "skill"

# Experience fields: merged by company+date overlap
EXPERIENCE_FIELDS = {"title", "current_company", "experience_start", "experience_end"}


# ---------------------------------------------------------------------------
# Core confidence function
# ---------------------------------------------------------------------------

def compute_confidence(
    base_method_score: float,
    source_reliability_weight: float,
    has_corroboration: bool,
) -> float:
    """Compute claim confidence per the exact formula from PRD §7.

    ``claim_confidence = base_method_score × source_reliability_weight + corroboration_bonus``

    Capped at 1.0.

    Example (worked from PRD):
    - Structured match: 1.0 × 1.0 + 0 = 1.0
    - Corroborated prose: 0.85 × 0.8 + 0.15 = 0.83
    - The prose claim must never overtake the structured one.
    """
    score = base_method_score * source_reliability_weight
    if has_corroboration:
        score += CORROBORATION_BONUS
    return min(score, 1.0)


# ---------------------------------------------------------------------------
# Arbitrate entry point
# ---------------------------------------------------------------------------

def arbitrate_claims(claims: list[Claim]) -> dict[str, FieldResolution]:
    """Score all claims and resolve conflicts.

    Args:
        claims: Normalized claims from Stage 3.

    Returns:
        A dict mapping field names → ``FieldResolution`` objects.
        Each resolution contains the winning value and the full ranked
        claim list for provenance.
    """
    # Group claims by field
    by_field: dict[str, list[Claim]] = defaultdict(list)
    for c in claims:
        by_field[c.field].append(c)

    # --- Phase 1: Score all claims (detect corroboration) -----------------
    _score_all_claims(by_field)

    # --- Phase 2: Resolve each field --------------------------------------
    resolutions: dict[str, FieldResolution] = {}

    for field_name, field_claims in by_field.items():
        if field_name in UNION_FIELDS:
            resolutions[field_name] = _resolve_union(field_name, field_claims)
        elif field_name == SKILL_FIELD:
            resolutions[field_name] = _resolve_skills(field_claims)
        elif field_name in EXPERIENCE_FIELDS:
            # Experience fields are handled together below
            pass
        elif field_name in SINGULAR_FIELDS:
            resolutions[field_name] = _resolve_singular(field_name, field_claims)
        else:
            # Default: treat as singular
            resolutions[field_name] = _resolve_singular(field_name, field_claims)

    # --- Phase 3: Merge experience entries --------------------------------
    experience_resolution = _resolve_experience(by_field)
    if experience_resolution:
        resolutions["experience"] = experience_resolution

    return resolutions


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def _score_all_claims(by_field: dict[str, list[Claim]]) -> None:
    """Score every claim, detecting cross-source corroboration."""
    for field_name, field_claims in by_field.items():
        # Build a set of (source, normalized_value) pairs to detect corroboration
        source_values: dict[str, set] = defaultdict(set)
        for c in field_claims:
            if c.normalized_value is not None:
                nv = _hashable(c.normalized_value)
                source_values[nv].add(c.source)

        for c in field_claims:
            base = BASE_METHOD_SCORES.get(c.method, 0.6)
            weight = SOURCE_RELIABILITY_WEIGHTS.get(c.source, 0.8)

            # A claim with failed normalization gets base_method_score = 0
            if c.normalized_value is None:
                c.claim_confidence = 0.0
                continue

            # Corroboration: same normalized value from a different source
            nv = _hashable(c.normalized_value)
            corroborating_sources = source_values.get(nv, set())
            has_corroboration = len(corroborating_sources) > 1

            c.claim_confidence = compute_confidence(base, weight, has_corroboration)


def _hashable(value: Any) -> Any:
    """Convert a value to something hashable for set/dict operations."""
    if isinstance(value, dict):
        return tuple(sorted(value.items()))
    if isinstance(value, list):
        return tuple(value)
    return value


# ---------------------------------------------------------------------------
# Resolution strategies
# ---------------------------------------------------------------------------

def _resolve_singular(field_name: str, claims: list[Claim]) -> FieldResolution:
    """Highest confidence wins.  Ties (to 2dp) go to structured source."""
    # Filter out claims with no normalized value
    valid = [c for c in claims if c.normalized_value is not None]
    all_sorted = sorted(claims, key=lambda c: c.claim_confidence, reverse=True)

    if not valid:
        return FieldResolution(
            field=field_name,
            winner_value=None,
            claims=all_sorted,
            resolution="highest_confidence",
        )

    # Sort valid claims by confidence descending, then structured-source tiebreak
    valid.sort(
        key=lambda c: (
            round(c.claim_confidence, 2),
            1 if c.source == "csv" else 0,  # tiebreak: structured wins
        ),
        reverse=True,
    )

    return FieldResolution(
        field=field_name,
        winner_value=valid[0].normalized_value,
        claims=all_sorted,
        resolution="highest_confidence",
    )


def _resolve_union(field_name: str, claims: list[Claim]) -> FieldResolution:
    """Pool all values, dedup by normalized value.  Keep all claims for provenance."""
    seen_values: set = set()
    unique_values: list = []
    all_sorted = sorted(claims, key=lambda c: c.claim_confidence, reverse=True)

    for c in all_sorted:
        if c.normalized_value is None:
            continue
        nv = _hashable(c.normalized_value)
        if nv not in seen_values:
            seen_values.add(nv)
            unique_values.append(c.normalized_value)

    return FieldResolution(
        field=field_name,
        winner_value=unique_values,  # list of unique values
        claims=all_sorted,
        resolution="union",
    )


def _resolve_skills(claims: list[Claim]) -> FieldResolution:
    """Union of canonical skill names, each with individual confidence."""
    # Group by normalized skill name
    skill_groups: dict[str, list[Claim]] = defaultdict(list)
    for c in claims:
        if c.normalized_value is not None:
            skill_groups[c.normalized_value].append(c)

    # Build skill entries
    skill_entries: list[dict] = []
    for skill_name, skill_claims in skill_groups.items():
        # Best confidence for this skill
        best_conf = max(c.claim_confidence for c in skill_claims)
        sources = list({c.source for c in skill_claims})
        skill_entries.append({
            "name": skill_name,
            "confidence": round(best_conf, 4),
            "sources": sources,
        })

    # Sort by confidence descending
    skill_entries.sort(key=lambda s: s["confidence"], reverse=True)

    all_sorted = sorted(claims, key=lambda c: c.claim_confidence, reverse=True)

    return FieldResolution(
        field="skill",
        winner_value=skill_entries,
        claims=all_sorted,
        resolution="union",
    )


def _resolve_experience(
    by_field: dict[str, list[Claim]],
) -> FieldResolution | None:
    """Merge experience entries from different sources.

    Entries are merged when company names match (SequenceMatcher ≥ 0.85)
    and date ranges overlap by ≥ 1 month.  Within a merged entry, each
    sub-field is arbitrated individually.
    """
    # Collect experience claims grouped by their entry index within source
    entries_by_source: dict[str, list[dict]] = defaultdict(list)

    # Group experience fields by (source, entry_index)
    exp_claims = []
    for field_name in ("title", "current_company", "experience_start", "experience_end"):
        for c in by_field.get(field_name, []):
            exp_claims.append(c)

    if not exp_claims:
        return None

    # Parse entry index from location (e.g. "section:experience,entry:0")
    source_entries: dict[tuple[str, int], dict[str, Claim]] = defaultdict(dict)
    for c in exp_claims:
        entry_idx = _parse_entry_index(c.location)
        key = (c.source, entry_idx)
        source_entries[key][c.field] = c

    # Convert to list of structured entries per source
    all_entries: list[dict] = []
    for (source, idx), fields in source_entries.items():
        entry: dict = {
            "source": source,
            "index": idx,
            "company": fields.get("current_company"),
            "title": fields.get("title"),
            "start": fields.get("experience_start"),
            "end": fields.get("experience_end"),
        }
        all_entries.append(entry)

    # Merge entries across sources
    merged = _merge_experience_entries(all_entries)

    all_sorted = sorted(exp_claims, key=lambda c: c.claim_confidence, reverse=True)

    return FieldResolution(
        field="experience",
        winner_value=merged,
        claims=all_sorted,
        resolution="merged",
    )


def _merge_experience_entries(entries: list[dict]) -> list[dict]:
    """Merge experience entries from different sources.

    Two entries merge when:
    1. Company names match (SequenceMatcher ratio ≥ 0.85)
    2. Date ranges overlap by ≥ 1 month

    Within a merged entry, each sub-field is resolved by highest confidence.
    """
    if not entries:
        return []

    merged_groups: list[list[dict]] = []

    for entry in entries:
        merged = False
        for group in merged_groups:
            if _should_merge(entry, group[0]):
                group.append(entry)
                merged = True
                break
        if not merged:
            merged_groups.append([entry])

    result: list[dict] = []
    for group in merged_groups:
        result.append(_resolve_experience_group(group))

    return result


def _should_merge(a: dict, b: dict) -> bool:
    """Check if two experience entries should be merged."""
    # Company name similarity
    company_a = _get_claim_value(a.get("company"), normalized=True) or ""
    company_b = _get_claim_value(b.get("company"), normalized=True) or ""

    if not company_a or not company_b:
        return False

    ratio = SequenceMatcher(
        None, company_a.lower(), company_b.lower()
    ).ratio()

    if ratio < EXPERIENCE_COMPANY_MATCH_THRESHOLD:
        return False

    # Date overlap check (≥ 1 month)
    start_a = _get_claim_value(a.get("start"), normalized=True)
    end_a = _get_claim_value(a.get("end"), normalized=True)
    start_b = _get_claim_value(b.get("start"), normalized=True)
    end_b = _get_claim_value(b.get("end"), normalized=True)

    # If we don't have dates, just merge by company name
    if not start_a and not start_b:
        return True

    return _dates_overlap(start_a, end_a, start_b, end_b)


def _dates_overlap(
    start_a: str | None, end_a: str | None,
    start_b: str | None, end_b: str | None,
) -> bool:
    """Check if two date ranges overlap by ≥ 1 month."""
    # Convert YYYY-MM to comparable tuples
    def to_tuple(d: str | None) -> tuple[int, int] | None:
        if not d or d == "Present":
            return None
        try:
            parts = d.split("-")
            return (int(parts[0]), int(parts[1]))
        except (ValueError, IndexError):
            return None

    sa = to_tuple(start_a) or (1900, 1)
    ea = to_tuple(end_a) or (2099, 12)
    sb = to_tuple(start_b) or (1900, 1)
    eb = to_tuple(end_b) or (2099, 12)

    # Overlap exists if start of one is before end of the other (in both directions)
    # and overlap is ≥ 1 month
    overlap_start = max(sa, sb)
    overlap_end = min(ea, eb)

    if overlap_start <= overlap_end:
        return True
    return False


def _resolve_experience_group(group: list[dict]) -> dict:
    """Resolve a group of merged experience entries into one."""
    # For each sub-field, pick the claim with highest confidence
    best: dict[str, Any] = {
        "company": None, "title": None, "start": None, "end": None, "summary": None
    }

    for field_key in ("company", "title", "start", "end"):
        best_claim = None
        best_conf = -1.0
        for entry in group:
            claim = entry.get(field_key)
            if claim is not None and isinstance(claim, Claim):
                if claim.claim_confidence > best_conf and claim.normalized_value is not None:
                    best_conf = claim.claim_confidence
                    best_claim = claim

        if best_claim is not None:
            canonical_key = {
                "company": "company",
                "title": "title",
                "start": "start",
                "end": "end",
            }[field_key]
            best[canonical_key] = best_claim.normalized_value

    return best


def _get_claim_value(claim: Any, normalized: bool = False) -> Any:
    """Extract the value from a Claim object."""
    if claim is None:
        return None
    if isinstance(claim, Claim):
        return claim.normalized_value if normalized else claim.raw_value
    return claim


def _parse_entry_index(location: str) -> int:
    """Extract entry index from a location string like 'section:experience,entry:2'."""
    import re
    match = re.search(r"entry:(\d+)", location)
    if match:
        return int(match.group(1))
    # For CSV rows, use row number as entry index
    match = re.search(r"row:(\d+)", location)
    if match:
        return int(match.group(1))
    return 0
