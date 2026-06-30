import pytest
from pathlib import Path
from src.transformer.pipeline import run_pipeline
from src.transformer.schema import validate_canonical

PROJECT_ROOT = Path(__file__).parent.parent
MOCK_DATA_DIR = PROJECT_ROOT / "mock_data"

def test_pipeline_case_1_clean_match():
    csv_path = MOCK_DATA_DIR / "case_1_clean_match" / "recruiter.csv"
    resume_path = MOCK_DATA_DIR / "case_1_clean_match" / "resume.pdf"
    
    result = run_pipeline([str(csv_path)], [str(resume_path)])
    
    # Assert schema valid
    errors = validate_canonical(result)
    assert not errors, f"Schema validation errors: {errors}"
    
    assert result["full_name"] == "Nitish R"
    assert len(result["skills"]) > 0
    assert result["overall_confidence"] > 0.8 # High confidence due to corroboration
    
def test_pipeline_case_2_conflicting_data():
    csv_path = MOCK_DATA_DIR / "case_2_conflicting_data" / "recruiter.csv"
    resume_path = MOCK_DATA_DIR / "case_2_conflicting_data" / "resume.pdf"
    
    result = run_pipeline([str(csv_path)], [str(resume_path)])
    errors = validate_canonical(result)
    assert not errors
    
    # Name comma-inversion and casing corrected to match
    assert result["full_name"] == "Nitish R"
    # Company from CSV should win tie-break
    assert result["experience"][0]["company"] == "TechCorp AI"
    # Phones should merge to single E.164
    assert len(result["phones"]) == 1
    assert result["phones"][0] == "+919543696611"

def test_pipeline_case_3_missing_and_malformed():
    csv_path = MOCK_DATA_DIR / "case_3_missing_and_malformed" / "recruiter.csv"
    resume_path = MOCK_DATA_DIR / "case_3_missing_and_malformed" / "resume.pdf"
    
    # Run with verbose to check warnings
    result = run_pipeline([str(csv_path)], [str(resume_path)], verbose=True)
    
    warnings = result["warnings"]
    record = result["record"]
    
    errors = validate_canonical(record)
    assert not errors
    
    # Should have warning for malformed row
    assert any("row" in w["message"].lower() or "columns" in w["message"].lower() for w in warnings)
    
    # Education should be empty array, not missing
    assert record["education"] == []

def test_pipeline_case_4_unreadable_resume():
    csv_path = MOCK_DATA_DIR / "case_4_unreadable_resume" / "recruiter.csv"
    resume_path = MOCK_DATA_DIR / "case_4_unreadable_resume" / "resume.pdf"
    
    result = run_pipeline([str(csv_path)], [str(resume_path)], verbose=True)
    
    warnings = result["warnings"]
    record = result["record"]
    
    errors = validate_canonical(record)
    assert not errors
    
    # Should have warning for unreadable resume
    assert any("No extractable text" in w["message"] for w in warnings)
    
    # Should still process CSV data successfully
    assert record["full_name"] == "Nitish R"
    assert record["location"]["city"] == "Coimbatore"
    
    # Confidence should be 1.0 because there are only structured CSV claims
    assert record["overall_confidence"] == 1.0
    
    # Provenance should only contain CSV claims
    assert all(p["source"] == "csv" for p in record["provenance"])

def test_pipeline_no_usable_sources():
    # Only pass a file that doesn't exist
    result = run_pipeline(["/does/not/exist.csv"], [])
    
    assert result["status"] == "no_usable_sources"
    assert "record" in result
    
    # Degraded record should have 0 confidence
    assert result["record"]["overall_confidence"] == 0.0
