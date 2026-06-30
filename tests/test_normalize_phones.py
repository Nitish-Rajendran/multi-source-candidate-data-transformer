import pytest
from src.transformer.normalize.phones import normalize_phone

def test_normalize_phones():
    # Various formats collapse to same E.164
    assert normalize_phone("+91 9543696611") == "+919543696611"
    assert normalize_phone("09543696611") == "+919543696611"
    assert normalize_phone("9543696611") == "+919543696611"
    assert normalize_phone("+91-95436-96611") == "+919543696611"

def test_normalize_invalid_phones():
    assert normalize_phone("123") is None
    assert normalize_phone("not a phone") is None
    assert normalize_phone("") is None
    assert normalize_phone(None) is None
