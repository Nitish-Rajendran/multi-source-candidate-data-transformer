"""
Stage 2 — CSV Extractor: parse a recruiter CSV export into Claims.

Maps known column names to canonical field names.  Each populated cell
becomes one ``Claim`` with ``method="structured_field"`` and
``source="csv"``.

**Empty cells produce no claim** (not an empty-string claim) so they
can never accidentally win arbitration.

Malformed rows (wrong column count, encoding errors) are logged as
warnings and skipped — they never crash the pipeline.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..models import Claim
from ..errors import ExtractionWarning


# Map common CSV column names (lowercased) → canonical field names.
_COLUMN_MAP: dict[str, str] = {
    "name": "full_name",
    "full_name": "full_name",
    "full name": "full_name",
    "candidate_name": "full_name",
    "candidate name": "full_name",
    "email": "email",
    "email_address": "email",
    "email address": "email",
    "phone": "phone",
    "phone_number": "phone",
    "phone number": "phone",
    "mobile": "phone",
    "current_company": "current_company",
    "current company": "current_company",
    "company": "current_company",
    "title": "title",
    "job_title": "title",
    "job title": "title",
    "position": "title",
    "current_title": "title",
    "current title": "title",
    "location": "location",
    "city": "location_city",
    "country": "location_country",
    "skills": "skills",
    "headline": "headline",
    "linkedin": "linkedin",
    "github": "github",
}


def extract_from_csv(
    file_path: str,
) -> tuple[list[Claim], list[ExtractionWarning]]:
    """Parse a recruiter CSV and emit one ``Claim`` per populated cell.

    Args:
        file_path: Path to the CSV file.

    Returns:
        Tuple of (claims, warnings).
    """
    claims: list[Claim] = []
    warnings: list[ExtractionWarning] = []
    path = Path(file_path)

    try:
        text = path.read_text(encoding="utf-8-sig")  # handle BOM
    except (OSError, UnicodeDecodeError) as exc:
        warnings.append(ExtractionWarning(file_path, f"Cannot read CSV: {exc}"))
        return claims, warnings

    reader = csv.reader(text.splitlines())

    # --- Header row -------------------------------------------------------
    header_row = next(reader, None)
    if header_row is None:
        warnings.append(ExtractionWarning(file_path, "CSV file is empty"))
        return claims, warnings

    # Resolve header columns → canonical field names
    col_mapping: list[str | None] = []
    for col in header_row:
        normalized_col = col.strip().lower()
        mapped = _COLUMN_MAP.get(normalized_col)
        col_mapping.append(mapped)

    expected_cols = len(header_row)

    # --- Data rows --------------------------------------------------------
    for row_idx, row in enumerate(reader, start=2):  # 1-indexed, header is row 1
        # Skip completely empty rows
        if not any(cell.strip() for cell in row):
            continue

        # Malformed row (wrong column count)
        if len(row) != expected_cols:
            warnings.append(
                ExtractionWarning(
                    file_path,
                    f"Row {row_idx}: expected {expected_cols} columns, got {len(row)} — skipped",
                    row=row_idx,
                )
            )
            continue

        for col_idx, cell in enumerate(row):
            field_name = col_mapping[col_idx] if col_idx < len(col_mapping) else None
            if field_name is None:
                continue  # unmapped column

            value = cell.strip()
            if not value:
                continue  # empty cell → no claim

            # Skills may be comma-separated in a single cell
            if field_name == "skills":
                for skill in _split_skills(value):
                    claims.append(
                        Claim(
                            field="skill",
                            raw_value=skill,
                            source="csv",
                            method="structured_field",
                            location=f"row:{row_idx},col:{col_idx}",
                        )
                    )
            elif field_name == "linkedin":
                claims.append(
                    Claim(
                        field="linkedin",
                        raw_value=value,
                        source="csv",
                        method="structured_field",
                        location=f"row:{row_idx},col:{col_idx}",
                    )
                )
            elif field_name == "github":
                claims.append(
                    Claim(
                        field="github",
                        raw_value=value,
                        source="csv",
                        method="structured_field",
                        location=f"row:{row_idx},col:{col_idx}",
                    )
                )
            elif field_name in ("location_city", "location_country"):
                claims.append(
                    Claim(
                        field=field_name,
                        raw_value=value,
                        source="csv",
                        method="structured_field",
                        location=f"row:{row_idx},col:{col_idx}",
                    )
                )
            else:
                claims.append(
                    Claim(
                        field=field_name,
                        raw_value=value,
                        source="csv",
                        method="structured_field",
                        location=f"row:{row_idx},col:{col_idx}",
                    )
                )

    return claims, warnings


def _split_skills(value: str) -> list[str]:
    """Split a skills cell on common delimiters (comma, semicolon, pipe)."""
    import re

    tokens = re.split(r"[,;|]", value)
    return [t.strip() for t in tokens if t.strip()]
