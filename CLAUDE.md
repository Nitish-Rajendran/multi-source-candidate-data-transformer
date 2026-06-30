# Candidate Data Transformer

A modular Python pipeline that ingests candidate data from two source types (structured CSV exports and unstructured resume PDFs/DOCXs) and produces a clean, canonical JSON profile with full provenance and confidence scoring.

## Project Structure
- `src/transformer/`: Core package containing all pipeline stages.
  - `detect.py`: (Stage 1) Detects file type from magic bytes/content.
  - `extract/`: (Stage 2) Extracts raw claims via `csv_extractor.py` and `resume_extractor.py`.
  - `normalize/`: (Stage 3) Normalizes values (dates, phones, names, locations, skills).
  - `arbitrate.py`: (Stage 4) Arbitrates conflicting claims and computes confidence scores.
  - `canonical.py`: (Stage 5) Builds the standard candidate JSON schema.
  - `project.py`: (Stage 6) Optional runtime shape projection using custom configuration.
- `tests/`: Pytest suite covering all normalization, arbitration, and end-to-end functionality.
- `viewer/`: Standalone, self-contained HTML visualizer for canonical profiles.
- `main.py`: Entry point for running the pipeline.

## How to Run
Run the pipeline pointing to a CSV and/or a Resume PDF:
```bash
python main.py path/to/recruiter.csv path/to/resume.pdf --out-dir output/
```
For verbose warnings (e.g., malformed data alerts):
```bash
python main.py path/to/recruiter.csv path/to/resume.pdf --out-dir output/ --verbose
```
To run with a custom projection config:
```bash
python main.py path/to/recruiter.csv path/to/resume.pdf --config path/to/custom_config.json --out-dir output/
```

## Debugging Stages
Because the pipeline is completely stateless and relies entirely on JSON-serializable dataclasses (`Claim`, `FieldResolution`), you can dump the output of any stage to debug it:
```bash
# Example: Dump Stage 2 (Extraction) claims to debug the regex extractors
python main.py path/to/resume.pdf --dump-stage extract --out-dir output/
```
Available stages to dump: `detect`, `extract`, `normalize`, `arbitrate`.

## Running Tests
Run the comprehensive `pytest` test suite:
```bash
pytest tests/
```

## Guidelines
- **Modularity**: Never pass data through side effects. Every stage receives data, processes it, and returns it.
- **Normalization**: The single source of truth for normalizing data is `src/transformer/normalize/`. The projector (Stage 6) re-invokes these same methods when running normalizers.
- **Error Handling**: Detection and extraction errors are non-fatal. They yield `ExtractionWarning` objects instead of crashing. Only malformed schema configurations cause fatal validation errors.
- **Dataclasses**: Intermediate data structures are simple Python dataclasses with `to_dict()` and `from_dict()` for debugging serialization.
