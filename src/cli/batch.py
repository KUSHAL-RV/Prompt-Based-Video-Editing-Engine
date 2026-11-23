"""
Batch session runner.
Iterates through a folder of session YAML files and collects all results.
Usage: python -m src.cli.batch --input-dir test_sessions/ --output-dir batch_results/
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List

from src.cli.runner import run_session


def run_batch(input_dir: str, output_dir: str) -> Dict:
    """
    Execute all .yaml session files in input_dir, writing per-session results
    and a consolidated batch_summary.json.
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    session_files = sorted(input_path.glob("*.yaml")) + sorted(input_path.glob("*.yml"))
    if not session_files:
        print(f"No .yaml/.yml session files found in {input_dir}")
        return {"sessions": [], "total": 0, "passed": 0, "failed": 0}

    results: List[Dict] = []
    passed = 0
    failed = 0

    for sf in session_files:
        session_name = sf.stem
        session_output = output_path / session_name
        session_output.mkdir(parents=True, exist_ok=True)

        print(f"  Running: {sf.name} ...", end=" ")
        t0 = time.time()
        try:
            result = run_session(str(sf), str(session_output))
            elapsed = time.time() - t0
            results.append({
                "session": session_name,
                "file": str(sf),
                "status": "passed",
                "elapsed_s": round(elapsed, 3),
                "steps": len(result.get("steps", [])),
                "final_hash": result.get("final_timeline_hash", "")
            })
            passed += 1
            print(f"PASSED ({elapsed:.2f}s)")
        except Exception as exc:
            elapsed = time.time() - t0
            results.append({
                "session": session_name,
                "file": str(sf),
                "status": "failed",
                "elapsed_s": round(elapsed, 3),
                "error": str(exc)
            })
            failed += 1
            print(f"FAILED ({exc})")

    summary = {
        "total": len(session_files),
        "passed": passed,
        "failed": failed,
        "sessions": results
    }

    summary_path = output_path / "batch_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\nBatch complete: {passed}/{len(session_files)} passed. Summary: {summary_path}")
    return summary


def main():
    input_dir = "test_sessions"
    output_dir = "batch_results"
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--input-dir" and i + 1 < len(args):
            input_dir = args[i + 1]; i += 2
        elif args[i] == "--output-dir" and i + 1 < len(args):
            output_dir = args[i + 1]; i += 2
        else:
            i += 1
    run_batch(input_dir, output_dir)


if __name__ == "__main__":
    main()
