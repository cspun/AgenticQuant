"""Aggregate the published preliminary counts without regenerating model outputs."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    with (ROOT / "data/reference/language_comparison.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    summary = {
        "unique_test_requests": 24,
        "chat_sessions": 4,
        "case_level_outputs": 96,
        "scope": "Arithmetic aggregation of fixed summary counts; raw responses are not included.",
        "conditions": {},
    }
    for condition in ("Direct", "Product"):
        selected = [row for row in rows if row["condition"] == condition]
        summary["conditions"][condition] = {
            field: sum(int(row[field]) for row in selected)
            for field in ("n", "top1", "clarify", "fields")
        }
    (ROOT / "results/language_comparison_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
