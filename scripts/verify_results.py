"""Compare regenerated statistics with the numerical reference outputs.

Identifiers and commentary are not part of the numerical comparison. Simulation
values use explicit tolerances to accommodate small floating-point differences.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]



def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))



def compare_csv(name: str) -> int:
    actual = csv_rows(ROOT / "results" / name)
    reference = csv_rows(ROOT / "expected" / name)
    if len(actual) != len(reference):
        raise AssertionError(f"Row count differs in {name}")
    for i, (a, b) in enumerate(zip(actual, reference), start=1):
        if set(a) != set(b):
            raise AssertionError(f"Column mismatch in {name}")
        for key, value in b.items():
            try:
                equal = math.isclose(float(a[key]), float(value), rel_tol=1e-9, abs_tol=1e-8)
            except ValueError:
                equal = a[key] == value
            if not equal:
                raise AssertionError(f"Mismatch in {name}, row {i}, column {key}")
    return len(actual)



def main() -> None:
    counts = {}
    for name in ("simulation_macro.csv", "simulation_cells.csv", "simulation_sensitivity.csv", "simulation_convergence.csv"):
        counts[name] = compare_csv(name)
    grid = json.loads((ROOT / "results/constraint_grid_summary.json").read_text())
    ref_grid = json.loads((ROOT / "expected/constraint_grid_summary.json").read_text())
    for key, value in ref_grid.items():
        if isinstance(value, (int, float)) and grid[key] != value:
            raise AssertionError(f"Constraint-grid statistic differs: {key}")
    budget = json.loads((ROOT / "results/budget_trace.json").read_text())
    ref_budget = json.loads((ROOT / "expected/budget_trace.json").read_text())
    for row, ref in zip(budget, ref_budget):
        for key in ("budget_usd", "terminal_loss_limit_pct", "feasible_strikes", "balanced_strike", "status"):
            if row[key] != ref[key]:
                raise AssertionError(f"Budget trace differs: {key}")
    ratings = json.loads((ROOT / "results/semantic_alignment_summary.json").read_text())
    if (ratings["n_requests"], ratings["first_candidate_directly_aligned"], ratings["any_candidate_directly_aligned"]) != (108, 90, 96):
        raise AssertionError("Semantic aggregation differs from the recorded study.")
    report = {"passed": True, "verified_csv_rows": counts, "constraint_grid": "matched", "budget_trace": "matched", "semantic_aggregation": "matched", "absolute_tolerance": 1e-8, "relative_tolerance": 1e-9}
    (ROOT / "results/reproduction_check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
