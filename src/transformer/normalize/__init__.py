"""
Normalize sub-package — Stage 3 of the pipeline.

Dispatches normalization across all claims.  Each claim that fails to
normalize is **kept with ``normalized_value: None``**, not dropped —
it still appears in provenance but can never win arbitration (its
``base_method_score`` is treated as 0 once normalization fails).

This module is the **single normalization codepath** in the entire
codebase.  Both the main pipeline and the projector (§5.6) import
from here — normalization logic is never duplicated.
"""

from __future__ import annotations

from ..models import Claim
from .names import normalize_name
from .phones import normalize_phone
from .dates import normalize_date
from .skills import normalize_skill
from .location import normalize_location, normalize_country


# Registry of normalizer names → functions, used by the projector's
# ``normalize`` override to re-invoke the exact same codepath.
NORMALIZER_REGISTRY: dict[str, callable] = {
    "E164": normalize_phone,
    "canonical": lambda raw: normalize_skill(raw)[0],
}


def normalize_claims(
    claims: list[Claim],
    region: str | None = None,
) -> list[Claim]:
    """Run Stage 3 normalization on every claim in the list.

    Each claim is mutated in-place to set ``normalized_value`` and
    (for skills) ``is_canonical``.  Claims whose normalization fails
    get ``normalized_value = None`` but are never removed.

    Args:
        claims: The list of claims from Stage 2 (Extract).
        region: Optional ISO-3166 alpha-2 region for phone parsing.

    Returns:
        The same list (mutated in place), for convenience.
    """
    # Try to infer region from location claims if not provided
    if region is None:
        for c in claims:
            if c.field == "location_country" and c.raw_value:
                inferred = normalize_country(c.raw_value)
                if inferred:
                    region = inferred
                    break
            elif c.field == "location" and c.raw_value:
                loc = normalize_location(c.raw_value)
                if loc.get("country"):
                    region = loc["country"]
                    break

    for claim in claims:
        _normalize_one(claim, region)

    return claims


def _normalize_one(claim: Claim, region: str | None) -> None:
    """Normalize a single claim based on its field type."""
    field = claim.field

    if field == "full_name":
        claim.normalized_value = normalize_name(claim.raw_value)

    elif field == "email":
        # Email: lowercase, trim, dedup-ready
        email = claim.raw_value.strip().lower() if claim.raw_value else None
        claim.normalized_value = email

    elif field == "phone":
        claim.normalized_value = normalize_phone(claim.raw_value, region)

    elif field == "skill":
        canonical, is_canonical = normalize_skill(claim.raw_value)
        claim.normalized_value = canonical
        claim.is_canonical = is_canonical

    elif field == "location":
        claim.normalized_value = normalize_location(claim.raw_value)

    elif field == "location_city":
        claim.normalized_value = claim.raw_value.strip() if claim.raw_value else None

    elif field == "location_country":
        claim.normalized_value = normalize_country(claim.raw_value)

    elif field in ("experience_start", "experience_end"):
        claim.normalized_value = normalize_date(claim.raw_value)

    elif field in ("title", "current_company", "headline"):
        # Simple trim for text fields
        claim.normalized_value = claim.raw_value.strip() if claim.raw_value else None

    elif field in ("linkedin", "github"):
        # Trim and normalize URL
        url = claim.raw_value.strip() if claim.raw_value else None
        if url and not url.startswith("http"):
            url = "https://" + url
        claim.normalized_value = url

    elif field in ("education_degree", "education_institution"):
        claim.normalized_value = claim.raw_value.strip() if claim.raw_value else None

    else:
        # Unknown field type — pass through
        claim.normalized_value = claim.raw_value.strip() if claim.raw_value else None
