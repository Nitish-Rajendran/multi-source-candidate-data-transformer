import pytest
from datetime import datetime, timezone
from src.transformer.models import Claim, FieldResolution
from src.transformer.canonical import build_canonical

def test_build_canonical():
    resolutions = {
        "full_name": FieldResolution(field="full_name", winner_value="Nitish R", claims=[
            Claim(field="full_name", raw_value="Nitish", normalized_value="Nitish R", source="csv", method="str", location="", claim_confidence=1.0)
        ]),
        "email": FieldResolution(field="email", winner_value=["test@example.com"], claims=[Claim(field="email", raw_value="test", source="csv", method="str", claim_confidence=1.0)]),
        "phone": FieldResolution(field="phone", winner_value=["+919543696611"], claims=[Claim(field="phone", raw_value="123", source="csv", method="str", claim_confidence=0.8)]),
    }
    
    canonical = build_canonical(resolutions)
    
    assert canonical["full_name"] == "Nitish R"
    assert canonical["emails"] == ["test@example.com"]
    assert canonical["phones"] == ["+919543696611"]
    
    # Check overall_confidence
    assert canonical["overall_confidence"] > 0
    
    # Check candidate_id determinism
    canonical2 = build_canonical(resolutions)
    assert canonical["candidate_id"] == canonical2["candidate_id"]

def test_present_resolution():
    resolutions = {
        "experience": FieldResolution(field="experience", winner_value=[
            {"company": "A", "title": "B", "start": "2020-01", "end": "Present"}
        ], claims=[])
    }
    canonical = build_canonical(resolutions)
    exp = canonical["experience"][0]
    
    # Present should be resolved to current YYYY-MM
    now = datetime.now(timezone.utc)
    current_ym = f"{now.year}-{now.month:02d}"
    
    assert exp["end"] == current_ym

def test_overall_confidence_excludes_nulls():
    resolutions = {
        "full_name": FieldResolution(field="full_name", winner_value="Nitish R", claims=[Claim(field="full_name", raw_value="Nitish", source="csv", method="str", claim_confidence=1.0)]),
        "headline": FieldResolution(field="headline", winner_value=None, claims=[Claim(field="headline", raw_value="", source="csv", method="str", claim_confidence=0.0)]), # Missing
    }
    canonical = build_canonical(resolutions)
    # Since headline is missing, it should only average the populated fields (full_name = 1.0)
    assert canonical["overall_confidence"] == 1.0
