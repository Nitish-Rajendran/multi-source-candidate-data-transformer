"""
Normalize — location normalization.

Parses free-text location strings into structured
``{city, region, country}`` components and resolves country to
ISO-3166 alpha-2.  Unresolvable text (e.g. ``"Remote"``) leaves
``country: null`` rather than guessing.
"""

from __future__ import annotations

import re


# Common country name → ISO-3166 alpha-2 mapping (subset covering
# common values found in recruiter exports and resumes).
_COUNTRY_MAP: dict[str, str] = {
    "india": "IN",
    "ind": "IN",
    "in": "IN",
    "united states": "US",
    "usa": "US",
    "us": "US",
    "united states of america": "US",
    "united kingdom": "GB",
    "uk": "GB",
    "gb": "GB",
    "england": "GB",
    "canada": "CA",
    "ca": "CA",
    "australia": "AU",
    "au": "AU",
    "germany": "DE",
    "de": "DE",
    "france": "FR",
    "fr": "FR",
    "japan": "JP",
    "jp": "JP",
    "china": "CN",
    "cn": "CN",
    "singapore": "SG",
    "sg": "SG",
    "israel": "IL",
    "il": "IL",
    "netherlands": "NL",
    "nl": "NL",
    "ireland": "IE",
    "ie": "IE",
    "sweden": "SE",
    "se": "SE",
    "brazil": "BR",
    "br": "BR",
    "south korea": "KR",
    "korea": "KR",
    "kr": "KR",
    "uae": "AE",
    "united arab emirates": "AE",
    "dubai": "AE",
    "switzerland": "CH",
    "ch": "CH",
    "new zealand": "NZ",
    "nz": "NZ",
    "spain": "ES",
    "es": "ES",
    "italy": "IT",
    "it": "IT",
    "portugal": "PT",
    "pt": "PT",
    "mexico": "MX",
    "mx": "MX",
    "taiwan": "TW",
    "tw": "TW",
    "hong kong": "HK",
    "hk": "HK",
    "sri lanka": "LK",
    "lk": "LK",
    "bangladesh": "BD",
    "bd": "BD",
    "pakistan": "PK",
    "pk": "PK",
    "nepal": "NP",
    "np": "NP",
    "tamil nadu": "IN",
    "karnataka": "IN",
    "maharashtra": "IN",
    "telangana": "IN",
    "andhra pradesh": "IN",
    "delhi": "IN",
    "kerala": "IN",
    "west bengal": "IN",
    "gujarat": "IN",
    "rajasthan": "IN",
    "coimbatore": "IN",
    "bangalore": "IN",
    "bengaluru": "IN",
    "hyderabad": "IN",
    "mumbai": "IN",
    "chennai": "IN",
    "pune": "IN",
    "kolkata": "IN",
    "delhi ncr": "IN",
    "noida": "IN",
    "gurgaon": "IN",
    "gurugram": "IN",
}

# Indian state → region mapping
_INDIAN_REGIONS: dict[str, str] = {
    "tamil nadu": "Tamil Nadu",
    "karnataka": "Karnataka",
    "maharashtra": "Maharashtra",
    "telangana": "Telangana",
    "andhra pradesh": "Andhra Pradesh",
    "delhi": "Delhi",
    "delhi ncr": "Delhi",
    "kerala": "Kerala",
    "west bengal": "West Bengal",
    "gujarat": "Gujarat",
    "rajasthan": "Rajasthan",
    "uttar pradesh": "Uttar Pradesh",
}

# City → (region, country) mapping for well-known Indian cities
_CITY_LOOKUP: dict[str, tuple[str | None, str]] = {
    "coimbatore": ("Tamil Nadu", "IN"),
    "bangalore": ("Karnataka", "IN"),
    "bengaluru": ("Karnataka", "IN"),
    "hyderabad": ("Telangana", "IN"),
    "mumbai": ("Maharashtra", "IN"),
    "chennai": ("Tamil Nadu", "IN"),
    "pune": ("Maharashtra", "IN"),
    "kolkata": ("West Bengal", "IN"),
    "noida": ("Uttar Pradesh", "IN"),
    "gurgaon": ("Haryana", "IN"),
    "gurugram": ("Haryana", "IN"),
    "delhi": ("Delhi", "IN"),
    "new delhi": ("Delhi", "IN"),
    "ahmedabad": ("Gujarat", "IN"),
    "jaipur": ("Rajasthan", "IN"),
    "lucknow": ("Uttar Pradesh", "IN"),
    "kochi": ("Kerala", "IN"),
    "thiruvananthapuram": ("Kerala", "IN"),
}


def normalize_location(raw: str) -> dict[str, str | None]:
    """Parse a free-text location into structured components.

    Args:
        raw: Free-text location string (e.g. ``"Coimbatore, Tamil Nadu, India"``
             or ``"Remote"`` or ``"Bangalore"``).

    Returns:
        Dict with keys ``city``, ``region``, ``country`` (ISO-3166 alpha-2).
        Unresolvable components are ``None``.
    """
    result: dict[str, str | None] = {"city": None, "region": None, "country": None}

    if not raw or not raw.strip():
        return result

    cleaned = raw.strip()

    # Check for "Remote" — leave everything null
    if cleaned.lower() in ("remote", "remote work", "work from home", "wfh"):
        return result

    # Split on comma and analyze each part
    parts = [p.strip() for p in cleaned.split(",")]

    # Try to resolve from right-to-left (country → region → city)
    resolved_country = None
    resolved_region = None
    resolved_city = None

    for part in reversed(parts):
        part_lower = part.lower()

        # Try country
        if resolved_country is None:
            country_code = _COUNTRY_MAP.get(part_lower)
            if country_code:
                resolved_country = country_code
                # Check if this is also a region
                if part_lower in _INDIAN_REGIONS:
                    resolved_region = _INDIAN_REGIONS[part_lower]
                continue

        # Try region (Indian states)
        if resolved_region is None and part_lower in _INDIAN_REGIONS:
            resolved_region = _INDIAN_REGIONS[part_lower]
            if resolved_country is None:
                resolved_country = "IN"
            continue

        # Try city lookup
        if resolved_city is None and part_lower in _CITY_LOOKUP:
            city_info = _CITY_LOOKUP[part_lower]
            resolved_city = part.strip()
            if resolved_region is None:
                resolved_region = city_info[0]
            if resolved_country is None:
                resolved_country = city_info[1]
            continue

        # Otherwise, assign to the first unresolved component
        if resolved_city is None:
            resolved_city = part.strip()
        elif resolved_region is None:
            resolved_region = part.strip()

    result["city"] = resolved_city
    result["region"] = resolved_region
    result["country"] = resolved_country

    return result


def normalize_country(raw: str) -> str | None:
    """Resolve a country name/code to ISO-3166 alpha-2.

    Returns ``None`` if unresolvable.
    """
    if not raw or not raw.strip():
        return None

    code = _COUNTRY_MAP.get(raw.strip().lower())
    return code
