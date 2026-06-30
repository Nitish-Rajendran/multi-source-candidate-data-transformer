# Case 4: Unreadable Resume

## Edge Case Being Tested
Resume PDF is a scanned image with **zero extractable text**. The pipeline must:
1. Detect the PDF correctly (magic bytes)
2. Attempt text extraction → get empty string
3. Log a warning, return zero claims from the resume
4. Build the candidate successfully from the CSV alone

## Expected Output
- All fields populated from CSV only (no resume corroboration)
- `overall_confidence` should be visibly lower than Case 1 (no corroboration bonus)
- No resume claims in `provenance[]`
- Warnings include "No extractable text found in resume"
- Pipeline must NOT crash — the output should be valid schema-conforming JSON
