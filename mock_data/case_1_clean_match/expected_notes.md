# Case 1: Clean Match — Happy Path

## Edge Case Being Tested
CSV and resume agree on name, email, phone, current company, and skills. Demonstrates
the corroboration bonus pushing cross-source claims close together in confidence.

## Expected Output
- All fields populated with high confidence
- `overall_confidence` should be high (~0.9+) due to cross-source corroboration
- `provenance[]` shows both CSV and resume claims for the same fields
- Corroborated fields (email, phone, name) should show the corroboration bonus applied
- Skills union merges CSV and resume skill lists with individual confidence scores
