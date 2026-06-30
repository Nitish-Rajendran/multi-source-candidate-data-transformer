"""
Stage 2 — Resume Extractor: parse PDF/DOCX resumes into Claims.

Extracts text from the file, segments it into sections by header
detection, then runs pattern-based extraction within each section.

All extraction is **deterministic** — regex and heuristic only, no LLM.
A resume with zero extractable text (scanned image PDF) returns an
empty claim list, never an error.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..models import Claim
from ..errors import ExtractionWarning


# ---------------------------------------------------------------------------
# Section headers (case-insensitive)
# ---------------------------------------------------------------------------

_SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "experience": re.compile(
        r"^\s*(professional\s+experience|experience|work\s+history|employment|"
        r"work\s+experience|career\s+history)\s*$",
        re.IGNORECASE,
    ),
    "education": re.compile(
        r"^\s*(education|academic|qualifications|educational\s+background)\s*$",
        re.IGNORECASE,
    ),
    "skills": re.compile(
        r"^\s*(technical\s+skills|skills|core\s+competencies|competencies|"
        r"technologies|tech\s+stack)\s*$",
        re.IGNORECASE,
    ),
    "projects": re.compile(
        r"^\s*(projects|personal\s+projects|key\s+projects)\s*$",
        re.IGNORECASE,
    ),
    "certifications": re.compile(
        r"^\s*(certifications|professional\s+certifications|certificates|"
        r"licenses\s*&?\s*certifications)\s*$",
        re.IGNORECASE,
    ),
    "hackathons": re.compile(
        r"^\s*(hackathons|competitions|hackathons\s*&\s*competitive\s+achievements|"
        r"achievements|awards)\s*$",
        re.IGNORECASE,
    ),
}

# ---------------------------------------------------------------------------
# Regex patterns for field extraction
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
_PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s\-.]?)?"  # optional country code
    r"(?:\(?\d{2,5}\)?[\s\-.]?)?"  # optional area code
    r"\d{3,5}[\s\-.]?\d{3,5}"  # core number
)
_LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+", re.IGNORECASE)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+", re.IGNORECASE)
_URL_RE = re.compile(r"https?://[^\s,)]+")

# Date patterns for experience
_DATE_RANGE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|"
    r"\d{1,2}/\d{4}|\d{4})"
    r"\s*[-–—to]+\s*"
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|"
    r"\d{1,2}/\d{4}|\d{4}|[Pp]resent|[Cc]urrent|[Nn]ow)",
    re.IGNORECASE,
)

# Experience entry: "Title — Company" or "Title at Company" or just bold-like patterns
_EXP_TITLE_COMPANY_RE = re.compile(
    r"^(.+?)\s*[-–—]+\s*(.+?)(?:\s+\d|$)", re.MULTILINE
)

# Education degree keywords
_DEGREE_RE = re.compile(
    r"\b(B\.?Tech|B\.?S\.?c?|M\.?Tech|M\.?S\.?c?|B\.?E\.?|M\.?E\.?|MBA|Ph\.?D\.?|"
    r"Bachelor|Master|Diploma|Associate|B\.?A\.?|M\.?A\.?)\b",
    re.IGNORECASE,
)


def extract_from_resume(
    file_path: str,
    source_type: str,
) -> tuple[list[Claim], list[ExtractionWarning]]:
    """Parse a resume file (PDF or DOCX) and emit Claims.

    Args:
        file_path:   Path to the resume file.
        source_type: ``"resume_pdf"`` or ``"resume_docx"``.

    Returns:
        Tuple of (claims, warnings).  An unreadable file returns
        an empty claims list, not an exception.
    """
    claims: list[Claim] = []
    warnings: list[ExtractionWarning] = []

    # --- Extract raw text -------------------------------------------------
    text = _extract_text(file_path, source_type, warnings)
    if not text or not text.strip():
        warnings.append(
            ExtractionWarning(file_path, "No extractable text found in resume")
        )
        return claims, warnings

    # --- Segment into sections --------------------------------------------
    sections = _segment_sections(text)

    # --- Extract from contact block (top of resume) -----------------------
    contact_text = sections.get("header", "")
    claims.extend(_extract_contact(contact_text, source_type))

    # --- Extract from skills section --------------------------------------
    skills_text = sections.get("skills", "")
    if skills_text:
        claims.extend(_extract_skills(skills_text, source_type))

    # --- Extract from experience section ----------------------------------
    exp_text = sections.get("experience", "")
    if exp_text:
        claims.extend(_extract_experience(exp_text, source_type))

    # --- Extract from education section -----------------------------------
    edu_text = sections.get("education", "")
    if edu_text:
        claims.extend(_extract_education(edu_text, source_type))

    # --- Extract from projects section ------------------------------------
    proj_text = sections.get("projects", "")
    if proj_text:
        claims.extend(_extract_projects_skills(proj_text, source_type))

    # --- Scan full text for any missed contact info -----------------------
    claims.extend(_extract_global_links(text, contact_text, source_type))

    return claims, warnings


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------

def _extract_text(
    file_path: str, source_type: str, warnings: list[ExtractionWarning]
) -> str:
    """Extract plain text from a PDF or DOCX."""
    if source_type == "resume_pdf":
        return _extract_pdf_text(file_path, warnings)
    elif source_type == "resume_docx":
        return _extract_docx_text(file_path, warnings)
    return ""


def _extract_pdf_text(file_path: str, warnings: list[ExtractionWarning]) -> str:
    """Extract text from a PDF using pdfplumber."""
    try:
        import pdfplumber

        pages: list[str] = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                pages.append(page_text)
        return "\n".join(pages)
    except Exception as exc:
        warnings.append(
            ExtractionWarning(file_path, f"PDF extraction failed: {exc}")
        )
        return ""


def _extract_docx_text(file_path: str, warnings: list[ExtractionWarning]) -> str:
    """Extract text from a DOCX using python-docx."""
    try:
        from docx import Document

        doc = Document(file_path)
        paragraphs = [p.text for p in doc.paragraphs]
        return "\n".join(paragraphs)
    except Exception as exc:
        warnings.append(
            ExtractionWarning(file_path, f"DOCX extraction failed: {exc}")
        )
        return ""


# ---------------------------------------------------------------------------
# Section segmentation
# ---------------------------------------------------------------------------

def _segment_sections(text: str) -> dict[str, str]:
    """Split resume text into named sections based on header detection.

    Returns a dict mapping section name → text content.  The text before
    the first recognized section header is assigned to ``"header"``
    (typically the contact block).
    """
    lines = text.split("\n")
    sections: dict[str, str] = {}
    current_section = "header"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        # Check if this line is a section header
        matched_section = None
        for section_name, pattern in _SECTION_PATTERNS.items():
            if pattern.match(stripped):
                matched_section = section_name
                break

        if matched_section:
            # Save the previous section
            sections[current_section] = "\n".join(current_lines)
            current_section = matched_section
            current_lines = []
        else:
            current_lines.append(line)

    # Save the last section
    sections[current_section] = "\n".join(current_lines)

    return sections


# ---------------------------------------------------------------------------
# Contact extraction (from header / top block)
# ---------------------------------------------------------------------------

def _extract_contact(text: str, source_type: str) -> list[Claim]:
    """Extract name, email, phone from the contact/header block."""
    claims: list[Claim] = []

    # --- Name: usually the first substantial non-empty line ---------------
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        # The first line that looks like a name (not an email/phone/url)
        for line in lines:
            cleaned = line.strip()
            # Skip if it looks like an email, phone, or URL
            if _EMAIL_RE.search(cleaned) and len(cleaned) < 60:
                continue
            if _URL_RE.search(cleaned):
                continue
            # Simple heuristic: a name line has 2-5 words, mostly alpha
            words = cleaned.split()
            if 1 <= len(words) <= 6 and all(
                re.match(r"^[A-Za-z.\-\']+$", w) for w in words
            ):
                claims.append(
                    Claim(
                        field="full_name",
                        raw_value=cleaned,
                        source=source_type,
                        method="regex",
                        location="section:header",
                    )
                )
                break

    # --- Email ---
    for match in _EMAIL_RE.finditer(text):
        claims.append(
            Claim(
                field="email",
                raw_value=match.group(),
                source=source_type,
                method="regex",
                location="section:header",
            )
        )

    # --- Phone ---
    for match in _PHONE_RE.finditer(text):
        phone = match.group().strip()
        # Filter out numbers that are too short (likely not phones)
        digits = re.sub(r"\D", "", phone)
        if len(digits) >= 7:
            claims.append(
                Claim(
                    field="phone",
                    raw_value=phone,
                    source=source_type,
                    method="regex",
                    location="section:header",
                )
            )

    return claims


# ---------------------------------------------------------------------------
# Skills extraction
# ---------------------------------------------------------------------------

def _extract_skills(text: str, source_type: str) -> list[Claim]:
    """Extract skill tokens from the skills section."""
    claims: list[Claim] = []

    # Split on common delimiters and strip labels like "Languages:", "Tools:"
    # First remove label prefixes (e.g., "Languages & DSA:", "AI / Machine Learning:")
    cleaned = re.sub(
        r"^[A-Za-z\s/&]+:\s*", "", text, flags=re.MULTILINE
    )

    # Split on commas, semicolons, pipes, and newlines
    tokens = re.split(r"[,;|\n]", cleaned)

    seen: set[str] = set()
    for token in tokens:
        skill = token.strip()
        # Remove common noise
        skill = re.sub(r"^[-•·▪►]\s*", "", skill)  # bullet prefixes
        skill = skill.strip()

        if not skill or len(skill) < 2 or len(skill) > 60:
            continue

        # Skip if it looks like a sentence or description
        words = skill.split()
        if len(words) > 5:
            continue

        # Deduplicate within this extraction pass
        skill_lower = skill.lower()
        if skill_lower in seen:
            continue
        seen.add(skill_lower)

        claims.append(
            Claim(
                field="skill",
                raw_value=skill,
                source=source_type,
                method="regex",
                location="section:skills",
            )
        )

    return claims


# ---------------------------------------------------------------------------
# Experience extraction
# ---------------------------------------------------------------------------

def _extract_experience(text: str, source_type: str) -> list[Claim]:
    """Extract experience entries (title, company, dates) from the experience section.

    Strategy: Look for lines matching "Title - Company" pattern, skipping
    bullet points, date-only lines, and other noise.  Then look nearby
    for a date-range line.
    """
    claims: list[Claim] = []
    lines = text.split("\n")

    i = 0
    entry_idx = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # Skip bullet-point lines (descriptions, not titles)
        if re.match(r"^[-•·▪►]\s", line):
            i += 1
            continue

        # Skip date-only lines (handled separately below)
        if _DATE_RANGE_RE.match(line):
            i += 1
            continue

        # Try to detect a "Title — Company" or "Title - Company" line
        # The dash must not be a bullet prefix (already filtered above).
        # Require both parts to be at least 3 chars and look like
        # real role/company names (not sentence fragments).
        title_match = re.match(
            r"^([A-Za-z][A-Za-z0-9 ,.&']+?)\s+[-–—]+\s+([A-Za-z][A-Za-z0-9 ,.&']+?)$",
            line,
        )

        if title_match:
            title_part = title_match.group(1).strip()
            company_part = title_match.group(2).strip()

            # Both parts must be at least 3 characters
            if len(title_part) < 3 or len(company_part) < 3:
                i += 1
                continue

            # Skip if either part looks like a date (e.g. "Aug 2025")
            if re.match(r"^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{4}$", title_part, re.I):
                i += 1
                continue
            if re.match(r"^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{4}$", company_part, re.I):
                i += 1
                continue

            # Look at the next few lines for a date range
            date_start = None
            date_end = None
            search_text = ""
            for k in range(1, 3):
                if i + k < len(lines):
                    search_text += " " + lines[i + k].strip()

            date_match = _DATE_RANGE_RE.search(search_text)
            if date_match:
                date_start = date_match.group(1).strip()
                date_end = date_match.group(2).strip()

            # Remove date from company if it got mixed in
            company_part = _DATE_RANGE_RE.sub("", company_part).strip()

            entry_loc = f"section:experience,entry:{entry_idx}"

            claims.append(
                Claim(
                    field="title",
                    raw_value=title_part,
                    source=source_type,
                    method="context_inference",
                    location=entry_loc,
                )
            )

            claims.append(
                Claim(
                    field="current_company",
                    raw_value=company_part,
                    source=source_type,
                    method="context_inference",
                    location=entry_loc,
                )
            )

            if date_start:
                claims.append(
                    Claim(
                        field="experience_start",
                        raw_value=date_start,
                        source=source_type,
                        method="regex",
                        location=entry_loc,
                    )
                )

            if date_end:
                claims.append(
                    Claim(
                        field="experience_end",
                        raw_value=date_end,
                        source=source_type,
                        method="regex",
                        location=entry_loc,
                    )
                )

            entry_idx += 1

        i += 1

    return claims


# ---------------------------------------------------------------------------
# Education extraction
# ---------------------------------------------------------------------------

def _extract_education(text: str, source_type: str) -> list[Claim]:
    """Extract education entries from the education section."""
    claims: list[Claim] = []

    # Look for degree keywords
    for match in _DEGREE_RE.finditer(text):
        # Get the full line containing the degree
        start = text.rfind("\n", 0, match.start()) + 1
        end = text.find("\n", match.end())
        if end == -1:
            end = len(text)
        line = text[start:end].strip()

        claims.append(
            Claim(
                field="education_degree",
                raw_value=line,
                source=source_type,
                method="regex",
                location="section:education",
            )
        )

    # Look for institution names (lines that don't match degree patterns, look institutional)
    lines = text.split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        # Look for year patterns that might indicate end_year
        year_match = re.search(r"\b(20\d{2}|19\d{2})\b", stripped)
        if year_match and not _DEGREE_RE.search(stripped):
            # Might be an institution line with a year
            claims.append(
                Claim(
                    field="education_institution",
                    raw_value=stripped,
                    source=source_type,
                    method="context_inference",
                    location="section:education",
                )
            )

    return claims


# ---------------------------------------------------------------------------
# Project skills extraction
# ---------------------------------------------------------------------------

def _extract_projects_skills(text: str, source_type: str) -> list[Claim]:
    """Extract technology/skill tokens from project descriptions."""
    claims: list[Claim] = []

    # Look for tech stack annotations like "Python · TensorFlow · BERT"
    tech_pattern = re.compile(r"[A-Za-z0-9+#.\-]+(?:\s*[·•|]\s*[A-Za-z0-9+#.\-]+)+")
    for match in tech_pattern.finditer(text):
        techs = re.split(r"\s*[·•|]\s*", match.group())
        for tech in techs:
            tech = tech.strip()
            if tech and len(tech) >= 2:
                claims.append(
                    Claim(
                        field="skill",
                        raw_value=tech,
                        source=source_type,
                        method="context_inference",
                        location="section:projects",
                    )
                )

    return claims


# ---------------------------------------------------------------------------
# Global link extraction (LinkedIn, GitHub, portfolio)
# ---------------------------------------------------------------------------

def _extract_global_links(
    full_text: str, header_text: str, source_type: str
) -> list[Claim]:
    """Extract LinkedIn/GitHub URLs from the full text (avoiding header dupes)."""
    claims: list[Claim] = []

    for match in _LINKEDIN_RE.finditer(full_text):
        url = match.group()
        if not url.startswith("http"):
            url = "https://" + url
        claims.append(
            Claim(
                field="linkedin",
                raw_value=url,
                source=source_type,
                method="regex",
                location="section:header",
            )
        )

    for match in _GITHUB_RE.finditer(full_text):
        url = match.group()
        if not url.startswith("http"):
            url = "https://" + url
        claims.append(
            Claim(
                field="github",
                raw_value=url,
                source=source_type,
                method="regex",
                location="section:header",
            )
        )

    return claims
