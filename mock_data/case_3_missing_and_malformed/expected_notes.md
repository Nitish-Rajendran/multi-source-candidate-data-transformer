# Case 3: Missing and Malformed Data

## Edge Cases Being Tested
1. **Empty phone cell**: CSV has an empty phone column — must be treated as a missing claim,
   not an empty-string claim. It should never win arbitration by default.
2. **Malformed CSV row**: A row with too many columns must be logged as a warning and skipped,
   not crash the pipeline.
3. **Missing Education section**: Resume has no Education section — tests graceful field-empty
   handling. The `education` array should be empty `[]`, not an error.

## Expected Output
- Phone list may be empty (if resume also lacks a phone) or contain only resume-sourced phone
- Warnings should include the malformed row notification
- `education` should be `[]` (empty array, not missing key)
- Pipeline must not crash — the output should be valid JSON conforming to schema
