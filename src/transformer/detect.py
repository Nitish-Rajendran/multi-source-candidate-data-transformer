"""
Stage 1 — Detect: classify input files by content signature.

Sniffs magic bytes / structural markers rather than trusting file
extensions, so a mis-named file still routes to the right extractor.

Unreadable or unrecognized files are logged as warnings and skipped —
detection failures are **never fatal**.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from .models import DetectionResult
from .errors import ExtractionWarning


# Magic-byte prefixes
_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK\x03\x04"  # DOCX is a ZIP archive


def detect_sources(
    file_paths: list[str],
) -> tuple[list[DetectionResult], list[ExtractionWarning]]:
    """Classify each file path and return detection results + warnings.

    Returns:
        A tuple of (results, warnings).  Every input path gets exactly
        one ``DetectionResult``.  Files that cannot be read or classified
        appear with ``status="unreadable"`` and a companion warning.
    """
    results: list[DetectionResult] = []
    warnings: list[ExtractionWarning] = []

    for fp in file_paths:
        path = Path(fp)
        if not path.exists():
            w = ExtractionWarning(fp, f"File not found: {fp}")
            warnings.append(w)
            results.append(
                DetectionResult(fp, "unknown", status="unreadable", message="File not found")
            )
            continue

        if not path.is_file():
            w = ExtractionWarning(fp, f"Not a regular file: {fp}")
            warnings.append(w)
            results.append(
                DetectionResult(fp, "unknown", status="unreadable", message="Not a regular file")
            )
            continue

        try:
            source_type = _sniff(path)
        except Exception as exc:
            w = ExtractionWarning(fp, f"Error reading file: {exc}")
            warnings.append(w)
            results.append(
                DetectionResult(fp, "unknown", status="unreadable", message=str(exc))
            )
            continue

        if source_type == "unknown":
            w = ExtractionWarning(fp, "Unrecognized file format")
            warnings.append(w)
            results.append(
                DetectionResult(fp, "unknown", status="unreadable", message="Unrecognized format")
            )
        else:
            results.append(DetectionResult(fp, source_type, status="ok"))

    return results, warnings


def _sniff(path: Path) -> str:
    """Determine file type by content signature.

    Checks, in order:
    1. PDF magic bytes  →  ``"resume_pdf"``
    2. ZIP magic bytes (DOCX)  →  ``"resume_docx"``
    3. CSV structure (parseable header row with ≥2 columns)  →  ``"csv"``
    4. Otherwise  →  ``"unknown"``
    """
    # Read first 8 KB for sniffing
    raw = path.read_bytes()
    header = raw[:16]

    if header[:4] == _PDF_MAGIC:
        return "resume_pdf"

    if header[:4] == _ZIP_MAGIC:
        # DOCX is a ZIP with specific entries.  Quick heuristic: if
        # the ZIP contains "word/" we treat it as DOCX.
        try:
            import zipfile

            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
                if any(n.startswith("word/") for n in names):
                    return "resume_docx"
        except zipfile.BadZipFile:
            pass
        return "unknown"

    # Try CSV: decode first chunk as UTF-8 and see if csv.Sniffer
    # detects a valid delimiter + at least a header row with ≥ 2 columns.
    try:
        text = raw[:8192].decode("utf-8", errors="replace")
        # Quick reject: if the text looks like binary garbage, skip.
        printable_ratio = sum(c.isprintable() or c.isspace() for c in text) / max(len(text), 1)
        if printable_ratio < 0.85:
            return "unknown"

        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(text)
        reader = csv.reader(io.StringIO(text), dialect)
        first_row = next(reader, None)
        if first_row and len(first_row) >= 2:
            return "csv"
    except (csv.Error, UnicodeDecodeError):
        pass

    return "unknown"
