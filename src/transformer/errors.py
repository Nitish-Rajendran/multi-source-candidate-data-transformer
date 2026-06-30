"""
Custom exceptions for the candidate-transformer pipeline.

All pipeline errors are collected rather than fail-fast, so downstream
consumers see every problem at once.
"""

from __future__ import annotations


class ValidationError(Exception):
    """Raised when one or more required fields fail validation.

    Collects *all* failing fields into a single exception so the caller
    can surface every problem in one pass rather than fixing them one at
    a time.
    """

    def __init__(self, fields: list[str], message: str | None = None) -> None:
        self.fields = fields
        if message is None:
            message = (
                f"Validation failed for {len(fields)} field(s): "
                + ", ".join(fields)
            )
        super().__init__(message)

    def __repr__(self) -> str:
        return f"ValidationError(fields={self.fields!r})"


class ExtractionWarning:
    """Structured warning emitted during extraction (non-fatal).

    Stored in the pipeline run-report so callers can inspect what was
    skipped or degraded without parsing log text.
    """

    def __init__(
        self,
        source_path: str,
        message: str,
        *,
        row: int | None = None,
        section: str | None = None,
    ) -> None:
        self.source_path = source_path
        self.message = message
        self.row = row
        self.section = section

    def to_dict(self) -> dict:
        d: dict = {"source_path": self.source_path, "message": self.message}
        if self.row is not None:
            d["row"] = self.row
        if self.section is not None:
            d["section"] = self.section
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "ExtractionWarning":
        return cls(
            source_path=data["source_path"],
            message=data["message"],
            row=data.get("row"),
            section=data.get("section"),
        )

    def __repr__(self) -> str:
        loc = f" row={self.row}" if self.row else ""
        loc += f" section={self.section}" if self.section else ""
        return f"ExtractionWarning({self.source_path}: {self.message}{loc})"
