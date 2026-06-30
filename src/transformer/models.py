"""
Shared data models for the candidate-transformer pipeline.

Every inter-stage payload is JSON-serializable via `to_dict()` /
`from_dict()` so intermediate output can be dumped for debugging.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Claim — the atomic unit of extracted information
# ---------------------------------------------------------------------------

@dataclass
class Claim:
    """A single factual assertion extracted from one source.

    Attributes:
        field:            Canonical field name this claim maps to
                          (e.g. ``"full_name"``, ``"phone"``, ``"skills"``).
        raw_value:        The verbatim text found in the source.
        source:           Source type: ``"csv"``, ``"resume_pdf"``,
                          ``"resume_docx"``.
        method:           Extraction method: ``"structured_field"``,
                          ``"regex"``, or ``"context_inference"``.
        location:         Human-readable origin within the source
                          (e.g. ``"row:3"``, ``"section:Experience"``).
        normalized_value: Populated after the Normalize stage.  ``None``
                          means normalization failed — the claim is kept
                          for provenance but can never win arbitration.
        claim_confidence: Populated after the Arbitrate stage.
        is_canonical:     For skills only — whether the alias table
                          resolved this to a canonical name.
    """

    field: str
    raw_value: str
    source: str  # "csv" | "resume_pdf" | "resume_docx"
    method: str  # "structured_field" | "regex" | "context_inference"
    location: str = ""
    normalized_value: Any = None
    claim_confidence: float = 0.0
    is_canonical: bool = True

    # ---- serialization ----------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "field": self.field,
            "raw_value": self.raw_value,
            "source": self.source,
            "method": self.method,
            "location": self.location,
            "normalized_value": self.normalized_value,
            "claim_confidence": self.claim_confidence,
            "is_canonical": self.is_canonical,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Claim":
        return cls(
            field=data["field"],
            raw_value=data["raw_value"],
            source=data["source"],
            method=data["method"],
            location=data.get("location", ""),
            normalized_value=data.get("normalized_value"),
            claim_confidence=data.get("claim_confidence", 0.0),
            is_canonical=data.get("is_canonical", True),
        )


# ---------------------------------------------------------------------------
# DetectionResult — output of Stage 1 (Detect)
# ---------------------------------------------------------------------------

@dataclass
class DetectionResult:
    """Classification of a single input file.

    Attributes:
        path:        Absolute or relative file path as supplied by the user.
        source_type: One of ``"csv"``, ``"resume_pdf"``, ``"resume_docx"``,
                     or ``"unknown"``.
        status:      ``"ok"`` if the file can be processed, ``"unreadable"``
                     otherwise.
        message:     Optional detail when ``status == "unreadable"``.
    """

    path: str
    source_type: str  # "csv" | "resume_pdf" | "resume_docx" | "unknown"
    status: str = "ok"  # "ok" | "unreadable"
    message: str = ""

    def to_dict(self) -> dict:
        d = {
            "path": self.path,
            "source_type": self.source_type,
            "status": self.status,
        }
        if self.message:
            d["message"] = self.message
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "DetectionResult":
        return cls(
            path=data["path"],
            source_type=data["source_type"],
            status=data.get("status", "ok"),
            message=data.get("message", ""),
        )


# ---------------------------------------------------------------------------
# ArbitrationResult — output of Stage 4 (Arbitrate)
# ---------------------------------------------------------------------------

@dataclass
class FieldResolution:
    """Resolution for a single field after arbitration.

    Attributes:
        field:         The canonical field name.
        winner_value:  The resolved winning value (after normalization).
        claims:        All claims for this field, ranked by claim_confidence
                       descending.
        resolution:    How the winner was chosen: ``"highest_confidence"``,
                       ``"union"``, ``"merged"``.
    """

    field: str
    winner_value: Any = None
    claims: list[Claim] = field(default_factory=list)
    resolution: str = "highest_confidence"

    def to_dict(self) -> dict:
        return {
            "field": self.field,
            "winner_value": self.winner_value,
            "claims": [c.to_dict() for c in self.claims],
            "resolution": self.resolution,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "FieldResolution":
        return cls(
            field=data["field"],
            winner_value=data.get("winner_value"),
            claims=[Claim.from_dict(c) for c in data.get("claims", [])],
            resolution=data.get("resolution", "highest_confidence"),
        )
