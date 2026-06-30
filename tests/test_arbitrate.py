import pytest
from src.transformer.models import Claim
from src.transformer.arbitrate import arbitrate_claims, compute_confidence

def test_compute_confidence():
    # Structured source (no corroboration)
    assert compute_confidence(1.0, 1.0, False) == 1.0
    # Prose source (resume) with regex method (no corroboration)
    assert compute_confidence(0.8, 0.85, False) == 0.68
    # Prose source (resume) with context_inference (no corroboration)
    assert compute_confidence(0.6, 0.85, False) == 0.51
    # Prose source with corroboration bonus
    assert round(compute_confidence(0.8, 0.85, True), 2) == 0.83 # 0.68 + 0.15 = 0.83

def test_arbitrate_scalar_field():
    claims = [
        Claim(field="full_name", raw_value="Nitish R", normalized_value="Nitish R", source="csv", method="structured_field", location="row:1"),
        Claim(field="full_name", raw_value="NITISH R", normalized_value="Nitish R", source="resume_pdf", method="regex", location="header")
    ]
    resolutions = arbitrate_claims(claims)
    assert "full_name" in resolutions
    res = resolutions["full_name"]
    assert res.winner_value == "Nitish R"
    assert res.claims[0].claim_confidence == 1.0
    # Should have two claims in provenance
    assert len(res.claims) == 2

def test_arbitrate_tie_break():
    # When same value but different source, structured should be higher confidence anyway
    # But let's test if values are different
    claims = [
        Claim(field="headline", raw_value="TechCorp AI", normalized_value="TechCorp AI", source="csv", method="structured_field", location="row:1"),
        Claim(field="headline", raw_value="Sri Ramakrishna", normalized_value="Sri Ramakrishna", source="resume_pdf", method="regex", location="header")
    ]
    resolutions = arbitrate_claims(claims)
    res = resolutions["headline"]
    assert res.winner_value == "TechCorp AI" # CSV wins
    assert res.claims[0].claim_confidence == 1.0
    # The other claim is also in provenance but lost
    assert len(res.claims) == 2

def test_arbitrate_union_pool():
    claims = [
        Claim(field="skill", raw_value="Python", normalized_value="Python", source="csv", method="structured_field", location="row:1"),
        Claim(field="skill", raw_value="Java", normalized_value="Java", source="resume_pdf", method="regex", location="skills"),
        Claim(field="skill", raw_value="Python", normalized_value="Python", source="resume_pdf", method="regex", location="skills")
    ]
    resolutions = arbitrate_claims(claims)
    assert "skill" in resolutions
    res = resolutions["skill"]
    assert isinstance(res.winner_value, list)
    # Deduplicated Python + Java
    assert len(res.winner_value) == 2
    python_skill = next(s for s in res.winner_value if s["name"] == "Python")
    java_skill = next(s for s in res.winner_value if s["name"] == "Java")
    
    assert python_skill["confidence"] == 1.0
    assert len(python_skill["sources"]) == 2
    
    assert java_skill["confidence"] == 0.68 # 0.8 * 0.85
    assert len(java_skill["sources"]) == 1
