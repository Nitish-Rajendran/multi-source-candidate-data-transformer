# Eightfold Candidate Data Transformer

A robust, multi-source data transformer pipeline. It ingests messy candidate profiles from varying sources (CSV exports, PDF/DOCX Resumes), normalizes the data, and deterministically merges conflicting values into a single, clean canonical JSON profile with full provenance and confidence scoring.

## 📁 Repository Structure

The project has been structured for maximum professional clarity and separation of concerns:

```text
candidate-tracker/
├── src/transformer/         # Core engine (the pipeline)
│   ├── extract/             # Source-specific extractors (CSV, Resume)
│   ├── normalize/           # Normalization logic (Dates, Phones, Names, Skills)
│   ├── detect.py            # Magic-byte file detection
│   ├── arbitrate.py         # Confidence scoring & conflict resolution
│   ├── canonical.py         # Final schema compilation
│   └── project.py           # Runtime projection & shaping layer
├── tests/                   # Extensive pytest suite (33 tests covering all edge cases)
├── mock_data/               # Sample inputs (clean, conflicting, malformed)
├── viewer/                  # Standalone HTML viewer for visualizing JSON profiles
├── main.py                  # One-Point Execution File (CLI)
├── pyproject.toml           # Build system config
└── requirements.txt         # Dependencies
```

## 🚀 Execution Steps

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Pipeline Interactively (Recommended)
The easiest way to run the pipeline is through the interactive menu. It will automatically detect available test cases in the `mock_data` folder and ask you which one to run.
```bash
python main.py
```

### 3. Run the Pipeline via CLI
If you prefer explicit command-line arguments:
```bash
python main.py run --csv mock_data/case_1_clean_match/recruiter.csv --resume mock_data/case_1_clean_match/resume.pdf --out output/case_1.json
```

### 4. Use a Custom Projection Config
You can dynamically reshape the final output JSON using a projection configuration.
```bash
python main.py run --csv mock_data/case_2_conflicting_data/recruiter.csv --resume mock_data/case_2_conflicting_data/resume.pdf --config mock_data/custom_config_example.json --out output/case_2_custom.json
```

### 5. View the Output (UI)
Open `viewer/index.html` in your web browser. This is a standalone, glassmorphism UI that visually renders the output profiles. It includes a detailed **provenance** view with color-coded confidence metrics, allowing you to see exactly where every data point originated.

### 6. Run the Tests
We have implemented 33 comprehensive unit tests validating everything from detection signatures to edge cases in arbitration.
```bash
pytest tests/
```

## 🔄 Pipeline Workflow

The pipeline operates **statelessly** across 6 distinct stages. Every stage accepts and emits plain JSON-serializable dataclasses (`Claim`, `FieldResolution`). This allows any stage to be dumped and debugged in isolation (e.g., `python main.py run ... --dump-stage extract`).

1. **Detect**: Identifies file types safely by inspecting magic bytes (`%PDF`, `PK...` for DOCX) rather than trusting file extensions.
2. **Extract**: Parses files into raw, unnormalized `Claim` objects. Missing fields or garbage inputs yield `ExtractionWarning` objects instead of fatal crashes.
3. **Normalize**: Standardizes raw text (e.g., E.164 phones, ISO-3166 countries, canonical skill names). Failed normalizations are kept as provenance but disabled from winning arbitration.
4. **Arbitrate**: Scores all claims using a defined formula: `(Method Score × Source Weight) + Corroboration Bonus`. A structured source always wins against regex unless overridden. Merges overlapping fields (e.g. Experience).
5. **Canonical Build**: Assembles the winning claims into the canonical schema and computes a deterministic `candidate_id` via SHA-256 hash of the normalized email and name.
6. **Project (Optional)**: Transforms the canonical JSON using a runtime configuration (selecting fields, renaming keys, applying specific on_missing behaviors).

## 🧠 Design Decisions & Justifications

### 1. Deterministic & Explainable Architecture
*Requirement: Same inputs produce same outputs; every field is traceable.*
- **Decision**: The entire system is built on a stateless map-reduce philosophy. There are no side effects and no LLMs.
- **Justification**: Using LLMs for data extraction introduces non-determinism, hallucinations, and unexplainable choices. By using structured parsers and heuristic regex, every decision is strictly algorithmic. Every extracted value carries a `Claim` object tracking its origin (source, method, raw value) which is ultimately surfaced in the `provenance` array.

### 2. Robustness via Graceful Degradation
*Requirement: Missing/garbage sources must not crash the run.*
- **Decision**: Errors at the detection or extraction stages are trapped and logged as `ExtractionWarning`s instead of Exceptions. 
- **Justification**: If a recruiter uploads a corrupted PDF alongside a pristine CSV, the system should gracefully degrade by relying solely on the CSV, rather than crashing the batch job. It will output a lower `overall_confidence` score but still yield valid JSON.

### 3. Arbitration Strategy
*Requirement: Resolve conflicts and assign confidence.*
- **Decision**: Implemented a hard-coded weighted matrix. `claim_confidence = base_method_score × source_reliability_weight + corroboration_bonus`.
- **Justification**: Structured data (like a CSV row `phone: 12345`) is inherently more reliable than unstructured data (like finding 10 digits near the word "Call" in a PDF). This ensures that "wrong-but-confident is worse than honestly-empty" is handled correctly; we heavily penalize unstructured heuristics unless corroborated by another source. 

### 4. Sequence Matching for Experience Merging
*Requirement: Deduplicate across sources.*
- **Decision**: Uses `difflib.SequenceMatcher` (threshold ≥ 0.85) on company names and verifies date overlap (≥ 1 month).
- **Justification**: Different sources format names differently (e.g. "TechCorp" vs "TechCorp Inc."). A strict string match (`==`) is too brittle, but embedding/LLM comparison is overkill and non-deterministic. Sequence matching provides a fast, robust middle ground for canonicalizing overlapping job history.

### 5. Runtime Configuration (Projection) Layer
*Requirement: Accept a runtime config that reshapes the output.*
- **Decision**: Built a completely distinct `project.py` layer that applies *after* the canonical schema is built.
- **Justification**: Modifying the core extraction logic to support arbitrary downstream schemas would pollute the engine. By making the Projector a post-processing step, the core engine always targets the single Canonical Schema. The Projector acts as a flexible GraphQL-like resolver.

## 🛡️ Edge Cases Handled
- **Garbage Files**: Passing a `.txt` file masquerading as a `.pdf` is caught by magic byte detection and safely skipped.
- **Unparseable Dates**: "Current", "Present", and "Now" are detected mathematically and resolved to the UTC execution month.
- **Skills Aliasing**: Identifies technical subsets. `React.js` and `ReactJS` are normalized to `React` using a static alias table.
- **Union Field Deduplication**: An array of phones extracted from both a resume and a CSV are normalized to E.164 and deduplicated in the final array.
- **Corroboration Bonus**: If a resume regex finds a skill "Python" and the CSV also states "Python", the confidence score of both claims receives a `+0.15` bonus, boosting its trustworthiness.

## ❌ Descoped / Assumptions
- **OCR**: Assumes PDFs have embedded text. Scanned images are not processed (returns no extracted claims).
- **Scale Infrastructure**: The pipeline processes one candidate at a time. For thousands of candidates, it is assumed this Python script would be wrapped in an orchestrator like Airflow or Celery to run in parallel.
- **Complex ATS JSON**: For the structured source, we implemented standard CSV parsing. The architecture supports simply dropping in an ATS JSON extractor into the `extract/` directory.

## 📸 Sample Outputs

Below are sample outputs from the application.

<p align="center">
  <img src="public/1.png" alt="Sample Output 1" width="30%">
  <img src="public/2.png" alt="Sample Output 2" width="30%">
  <img src="public/3.png" alt="Sample Output 3" width="30%">
</p>
