import pytest
from src.transformer.normalize.names import normalize_name

def test_normalize_comma_inversion():
    assert normalize_name("Doe, Jane") == "Jane Doe"
    assert normalize_name("R, Nitish") == "Nitish R"

def test_normalize_all_caps():
    assert normalize_name("NITISH R") == "Nitish R"
    assert normalize_name("JANE DOE") == "Jane Doe"

def test_normalize_whitespace():
    assert normalize_name("  Nitish   R  ") == "Nitish R"

def test_normalize_empty():
    assert normalize_name("") is None
    assert normalize_name("   ") is None
    assert normalize_name(None) is None

def test_normalize_already_clean():
    assert normalize_name("Nitish R") == "Nitish R"
