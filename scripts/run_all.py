"""Run the companion artifact from its release data; no network or model calls."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="Run tests and catalogue/semantic checks without the Monte Carlo study.")
    args = parser.parse_args()
    for folder in ("results", "figures", "tables", "provenance", "data/generated"):
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    steps = [
        ("unit_tests", ["-m", "pytest", "-q", "tests"]),
        ("intent_summary", ["scripts/aggregate_intents.py"]),
        ("language_summary", ["scripts/aggregate_language_comparison.py"]),
        ("catalogue_checks", ["scripts/run_archive_tests.py"]),
        ("budget_trace", ["scripts/run_budget_trace.py"]),
    ]
    if not args.quick:
        steps.extend([
            ("simulation", ["scripts/run_simulation.py"]),
            ("figures", ["scripts/make_figures.py"]),
            ("verification", ["scripts/verify_results.py"]),
        ])
    environment = {
        "python": platform.python_version(), "operating_system": platform.system(),
        "architecture": platform.machine(),
        "dependencies": {package: importlib.metadata.version(package) for package in ("numpy", "scipy", "matplotlib", "pytest")},
    }
    (ROOT / "provenance/environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    records = []
    for number, (label, command) in enumerate(steps, start=1):
        started = dt.datetime.now(dt.timezone.utc).isoformat()
        result = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, text=True)
        # Execution locations are not needed to reproduce the experiment.
        log_text = (result.stdout + "\n" + result.stderr).replace(str(ROOT), ".")
        logfile = ROOT / "provenance" / f"{label}.log"
        logfile.write_text(log_text, encoding="utf-8")
        records.append({"step": label, "command": ["python", *command], "started_utc": started, "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "return_code": result.returncode, "log": str(logfile.relative_to(ROOT)), "sha256": hashlib.sha256(logfile.read_bytes()).hexdigest()})
        (ROOT / "provenance/execution.json").write_text(json.dumps(records, indent=2) + "\n")
        print(f"[{number}/{len(steps)}] {label}: {'passed' if result.returncode == 0 else 'FAILED'}", flush=True)
        if result.returncode:
            print(log_text, file=sys.stderr)
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
