import pytest
from src.transformer.project import project_and_validate
from src.transformer.errors import ValidationError

@pytest.fixture
def sample_canonical():
    return {
        "candidate_id": "123",
        "full_name": "Nitish R",
        "emails": ["test@example.com"],
        "phones": ["+919543696611"],
        "location": {"city": "Coimbatore"},
        "skills": [{"name": "Python", "confidence": 1.0}],
        "provenance": [
            {"field": "full_name", "claim_confidence": 1.0}
        ],
        "overall_confidence": 0.9
    }

def test_project_on_missing_null(sample_canonical):
    config = {
        "fields": [
            {"path": "full_name", "type": "string"},
            {"path": "missing_field", "type": "string"}
        ],
        "on_missing": "null"
    }
    result = project_and_validate(sample_canonical, config)
    assert result["full_name"] == "Nitish R"
    assert result["missing_field"] is None

def test_project_on_missing_omit(sample_canonical):
    config = {
        "fields": [
            {"path": "full_name", "type": "string"},
            {"path": "missing_field", "type": "string"}
        ],
        "on_missing": "omit"
    }
    result = project_and_validate(sample_canonical, config)
    assert "full_name" in result
    assert "missing_field" not in result

def test_project_on_missing_error(sample_canonical):
    config = {
        "fields": [
            {"path": "full_name", "type": "string"},
            {"path": "missing_field", "type": "string", "required": True},
            {"path": "another_missing", "type": "string", "required": True}
        ],
        "on_missing": "error"
    }
    with pytest.raises(ValidationError) as exc:
        project_and_validate(sample_canonical, config)
    
    assert "missing_field" in exc.value.fields
    assert "another_missing" in exc.value.fields

def test_project_confidence_sidecar(sample_canonical):
    config = {
        "fields": [
            {"path": "full_name", "type": "string"}
        ],
        "include_confidence": True
    }
    result = project_and_validate(sample_canonical, config)
    assert result["full_name"] == "Nitish R"
    assert result["full_name_confidence"] == 1.0
    assert result["overall_confidence"] == 0.9

def test_project_array_wildcard(sample_canonical):
    config = {
        "fields": [
            {"path": "flat_skills", "from": "skills[].name", "type": "string[]"}
        ],
        "on_missing": "omit"
    }
    result = project_and_validate(sample_canonical, config)
    assert result["flat_skills"] == ["Python"]
