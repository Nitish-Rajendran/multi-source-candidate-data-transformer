import pytest
from src.transformer.normalize.dates import normalize_date

def test_normalize_valid_dates():
    assert normalize_date("Aug 2025") == "2025-08"
    assert normalize_date("August 2025") == "2025-08"
    assert normalize_date("2024-06") == "2024-06"
    assert normalize_date("12/2024") == "2024-12"

def test_normalize_present():
    assert normalize_date("Present") == "Present"
    assert normalize_date("Current") == "Present"
    assert normalize_date("Now") == "Present"
    assert normalize_date("present") == "Present"

def test_normalize_expected_dates():
    assert normalize_date("Expected May 2027") == "2027-05"

def test_normalize_unparseable_dates():
    assert normalize_date("Unknown Date") is None
    assert normalize_date("") is None
    assert normalize_date(None) is None
