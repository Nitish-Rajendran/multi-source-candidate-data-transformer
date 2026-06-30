"""
Pipeline orchestrator — wires all six stateless stages.

    Detect → Extract → Normalize → Arbitrate → Build Canonical → Project & Validate

Each stage consumes only the previous stage's JSON-serializable output.
The ``dump_stage`` parameter allows dumping any intermediate stage's
output for debugging.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .detect import detect_sources
from .extract.csv_extractor import extract_from_csv
from .extract.resume_extractor import extract_from_resume
from .normalize import normalize_claims
from .arbitrate import arbitrate_claims
from .canonical import build_canonical
from .project import project_and_validate
from .models import Claim, DetectionResult
from .errors import ExtractionWarning


# Valid stage names for --dump-stage
STAGE_NAMES = ("detect", "extract", "normalize", "arbitrate", "canonical", "project")


def run_pipeline(
    csv_paths: list[str],
    resume_paths: list[str],
    config_path: str | None = None,
    dump_stage: str | None = None,
    verbose: bool = False,
) -> dict:
    """Run the full 6-stage pipeline.

    Args:
        csv_paths:    List of CSV file paths.
        resume_paths: List of resume file paths (PDF/DOCX).
        config_path:  Optional path to a projection config JSON.
        dump_stage:   If set, return the intermediate output of this
                      stage instead of the final result.
        verbose:      If True, include warnings in the output.

    Returns:
        The final (or intermediate) JSON-serializable dict.
    """
    all_warnings: list[ExtractionWarning] = []
    all_paths = csv_paths + resume_paths

    # =====================================================================
    # Stage 1: Detect
    # =====================================================================
    detection_results, detect_warnings = detect_sources(all_paths)
    all_warnings.extend(detect_warnings)

    if dump_stage == "detect":
        return _wrap_output(
            [r.to_dict() for r in detection_results],
            all_warnings, verbose,
        )

    # Check if any sources are usable
    usable = [r for r in detection_results if r.status == "ok"]
    if not usable:
        # No usable sources — return degraded record (exit code 2 in CLI)
        from .schema import empty_canonical
        degraded = empty_canonical()
        degraded["overall_confidence"] = 0.0
        degraded["provenance"] = []
        result = {"record": degraded, "status": "no_usable_sources"}
        if verbose:
            result["warnings"] = [w.to_dict() for w in all_warnings]
        return result

    # =====================================================================
    # Stage 2: Extract
    # =====================================================================
    all_claims: list[Claim] = []

    for detection in detection_results:
        if detection.status != "ok":
            continue

        if detection.source_type == "csv":
            claims, warnings = extract_from_csv(detection.path)
            all_claims.extend(claims)
            all_warnings.extend(warnings)

        elif detection.source_type in ("resume_pdf", "resume_docx"):
            claims, warnings = extract_from_resume(
                detection.path, detection.source_type
            )
            all_claims.extend(claims)
            all_warnings.extend(warnings)

    if dump_stage == "extract":
        return _wrap_output(
            [c.to_dict() for c in all_claims],
            all_warnings, verbose,
        )

    # =====================================================================
    # Stage 3: Normalize
    # =====================================================================
    normalize_claims(all_claims)

    if dump_stage == "normalize":
        return _wrap_output(
            [c.to_dict() for c in all_claims],
            all_warnings, verbose,
        )

    # =====================================================================
    # Stage 4: Arbitrate
    # =====================================================================
    resolutions = arbitrate_claims(all_claims)

    if dump_stage == "arbitrate":
        return _wrap_output(
            {k: v.to_dict() for k, v in resolutions.items()},
            all_warnings, verbose,
        )

    # =====================================================================
    # Stage 5: Build Canonical
    # =====================================================================
    canonical = build_canonical(resolutions)

    if dump_stage == "canonical":
        return _wrap_output(canonical, all_warnings, verbose)

    # =====================================================================
    # Stage 6: Project & Validate
    # =====================================================================
    config = None
    if config_path:
        config = json.loads(Path(config_path).read_text(encoding="utf-8"))

    result = project_and_validate(canonical, config)

    if dump_stage == "project":
        return _wrap_output(result, all_warnings, verbose)

    # Final output
    if verbose:
        return {"record": result, "warnings": [w.to_dict() for w in all_warnings]}

    return result


def _wrap_output(
    data: Any,
    warnings: list[ExtractionWarning],
    verbose: bool,
) -> dict:
    """Wrap stage output with optional warnings."""
    if verbose:
        return {"data": data, "warnings": [w.to_dict() for w in warnings]}
    if isinstance(data, dict):
        return data
    return {"data": data}
