"""
Normalize — phone number normalization.

Converts phone numbers to E.164 format using the ``phonenumbers``
library.  Default region is ``IN`` (India) unless a location claim
suggests otherwise.  Failed parses result in ``normalized_value: null``
— the claim is kept for provenance but cannot win arbitration.
"""

from __future__ import annotations

import phonenumbers


# Fallback region when no location context is available.
DEFAULT_REGION = "IN"


def normalize_phone(raw: str, region: str | None = None) -> str | None:
    """Parse a phone string into E.164 format.

    Args:
        raw:    The raw phone number string.
        region: ISO-3166 alpha-2 region code for parsing.  Falls back to
                ``DEFAULT_REGION`` (``"IN"``) if not supplied.

    Returns:
        E.164 string (e.g. ``"+919543696611"``) or ``None`` if the
        input cannot be parsed into a valid number.
    """
    if not raw or not raw.strip():
        return None

    region = region or DEFAULT_REGION

    try:
        parsed = phonenumbers.parse(raw.strip(), region)
    except phonenumbers.NumberParseException:
        return None

    if not phonenumbers.is_valid_number(parsed):
        # Still try to format it — some numbers are valid in the region
        # even if the library is uncertain
        if not phonenumbers.is_possible_number(parsed):
            return None

    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
