# Case 2: Conflicting Data

## Edge Cases Being Tested
1. **Phone format difference**: CSV has `09543696611` (local format), resume has `+91 9543696611`
   (E.164 prefix). After normalization, both should collapse to `+919543696611` — this is NOT
   a conflict, it's a corroboration.
2. **Comma-inverted name**: CSV has `"R, Nitish"`, resume has `"NITISH R"`. Comma-inversion
   correction in Normalize must fix the CSV name before arbitration so they compare equal.
3. **Company disagreement**: CSV says `TechCorp AI`, resume's most recent role is `Sri Ramakrishna
   Hospital`. Structured source (CSV) should win on ties or equal-ish confidence scores.

## Expected Output
- Phone list should have only ONE entry (collapsed after normalization)
- Name should be `Nitish R` (comma-inversion corrected)
- `current_company` should be from CSV (`TechCorp AI`) since structured wins on ties
- Provenance shows both versions of phone/name with different raw_values but same normalized_value
