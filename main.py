#!/usr/bin/env python3
"""
CLI entry point for the candidate-transformer pipeline.

Usage:
    python main.py                              # Interactive menu mode
    python main.py run --csv recruiter.csv --resume resume.pdf --out output.json
    python main.py run --csv ... --resume ... --config config.json --out output.json
    python main.py run --csv ... --resume ... --dump-stage extract --out debug.json

Exit codes:
    0  Success
    1  Validation error (missing required fields when on_missing=error)
    2  No usable sources found (pipeline returns degraded record)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.transformer.pipeline import run_pipeline, STAGE_NAMES
from src.transformer.errors import ValidationError


def interactive_mode() -> int:
    print("==================================================")
    print("Candidate Data Transformer — Interactive Menu")
    print("==================================================\n")
    
    mock_data_dir = Path("mock_data")
    if not mock_data_dir.exists() or not mock_data_dir.is_dir():
        print("Error: mock_data directory not found.", file=sys.stderr)
        return 1
        
    cases = sorted([d for d in mock_data_dir.iterdir() if d.is_dir()])
    if not cases:
        print("No mock data cases found.", file=sys.stderr)
        return 1
        
    print("Available mock data cases:")
    for i, case in enumerate(cases, 1):
        print(f"  {i}. {case.name}")
        
    try:
        choice = input(f"\nSelect a case to run (1-{len(cases)}): ").strip()
        idx = int(choice) - 1
        if not (0 <= idx < len(cases)):
            raise ValueError
        selected_case = cases[idx]
    except (ValueError, EOFError, KeyboardInterrupt):
        print("\nInvalid choice or aborted.", file=sys.stderr)
        return 1
        
    csv_file = selected_case / "recruiter.csv"
    resume_file = selected_case / "resume.pdf"
    config_file = Path("mock_data/custom_config_example.json")
    
    csv_paths = [str(csv_file)] if csv_file.exists() else []
    resume_paths = [str(resume_file)] if resume_file.exists() else []
    
    if not csv_paths and not resume_paths:
        print(f"Error: No recruiter.csv or resume.pdf found in {selected_case.name}", file=sys.stderr)
        return 1
        
    print(f"\nSelected: {selected_case.name}")
    print(f"  Found CSV: {'Yes' if csv_file.exists() else 'No'}")
    print(f"  Found Resume: {'Yes' if resume_file.exists() else 'No'}")
    
    use_config = False
    if config_file.exists():
        ans = input("\nApply custom projection config? (y/N): ").strip().lower()
        use_config = ans == 'y'
        
    config_path = str(config_file) if use_config else None
    out_file = Path("output") / f"{selected_case.name}{'_custom' if use_config else ''}.json"
    
    print(f"\nRunning pipeline...")
    
    try:
        result = run_pipeline(
            csv_paths=csv_paths,
            resume_paths=resume_paths,
            config_path=config_path,
            dump_stage=None,
            verbose=False,
        )
    except ValidationError as exc:
        print(f"\n❌ Validation error: {exc}", file=sys.stderr)
        print(f"Missing fields: {', '.join(exc.fields)}", file=sys.stderr)
        return 1
        
    exit_code = 0
    if isinstance(result, dict) and result.get("status") == "no_usable_sources":
        print("\n⚠️ Warning: No usable sources found. Output is a degraded record.", file=sys.stderr)
        exit_code = 2
        result = result.get("record", result)
        
    output_json = json.dumps(result, indent=2, ensure_ascii=False)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(output_json, encoding="utf-8")
    
    print(f"✅ Success! Profile saved to: {out_file}\n")
    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="candidate-transformer",
        description="Multi-source candidate data transformer — produce canonical "
                    "JSON profiles from CSV exports and resume files.",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- "run" sub-command ------------------------------------------------
    run_parser = subparsers.add_parser(
        "run",
        help="Run the full pipeline on one candidate's source files.",
    )
    run_parser.add_argument(
        "--csv",
        action="append",
        default=[],
        metavar="PATH",
        help="Path to a recruiter CSV export (may be repeated).",
    )
    run_parser.add_argument(
        "--resume",
        action="append",
        default=[],
        metavar="PATH",
        help="Path to a resume file (PDF or DOCX; may be repeated).",
    )
    run_parser.add_argument(
        "--config",
        metavar="PATH",
        help="Path to a custom-output config JSON (see §9).",
    )
    run_parser.add_argument(
        "--out",
        metavar="PATH",
        help="Output file path. Defaults to stdout.",
    )
    run_parser.add_argument(
        "--dump-stage",
        choices=STAGE_NAMES,
        metavar="STAGE",
        help=f"Dump the intermediate output of a specific stage. "
             f"Choices: {', '.join(STAGE_NAMES)}",
    )
    run_parser.add_argument(
        "--verbose",
        action="store_true",
        help="Include warnings and skip log in output.",
    )

    if len(sys.argv) == 1:
        return interactive_mode()

    args = parser.parse_args()

    if args.command != "run":
        parser.print_help()
        return 0

    if not args.csv and not args.resume:
        run_parser.error("At least one --csv or --resume file is required.")
        return 1

    # --- Run pipeline -----------------------------------------------------
    try:
        result = run_pipeline(
            csv_paths=args.csv,
            resume_paths=args.resume,
            config_path=args.config,
            dump_stage=args.dump_stage,
            verbose=args.verbose,
        )
    except ValidationError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        print(f"Missing fields: {', '.join(exc.fields)}", file=sys.stderr)
        return 1

    # Check for degraded result (no usable sources)
    exit_code = 0
    if isinstance(result, dict) and result.get("status") == "no_usable_sources":
        print(
            "Warning: No usable sources found. Output is a degraded record.",
            file=sys.stderr,
        )
        exit_code = 2
        # Still output the degraded record
        result = result.get("record", result)

    # --- Output -----------------------------------------------------------
    output_json = json.dumps(result, indent=2, ensure_ascii=False)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output_json, encoding="utf-8")
        print(f"Output written to {args.out}", file=sys.stderr)
    else:
        print(output_json)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
