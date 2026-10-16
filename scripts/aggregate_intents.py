"""Check template resolution and summarize the released semantic annotations.

This command makes no model calls. The semantic ratings are fixed observations;
it checks joins and score ranges before calculating the paper's descriptive rates.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]



def read_jsonl(path: Path) -> list[dict]:
    """Read one JSON object per nonempty line."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]



def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")



def main() -> None:
    cases = read_jsonl(ROOT / "data/intents/narratives.jsonl")
    ratings = read_jsonl(ROOT / "data/intents/semantic_annotations.jsonl")
    templates = json.loads((ROOT / "data/intents/templates.json").read_text(encoding="utf-8"))
    metadata = json.loads((ROOT / "data/intents/metadata.json").read_text(encoding="utf-8"))
    template_ids = {row["id"] for row in templates}
    by_id = {row["case_id"]: row for row in ratings}
    case_ids = {row["case_id"] for row in cases}
    if len(by_id) != len(ratings) or len(case_ids) != len(cases) or set(by_id) != case_ids:
        raise ValueError("Case and annotation identifiers must be unique and match exactly.")

    first_actions: Counter[str] = Counter()
    scores: Counter[int] = Counter()
    direct_first = direct_any = resolved = mappings = 0
    for case in cases:
        alternatives = case["candidates"]
        if [item["label"] for item in alternatives] != list("ABC"):
            raise ValueError(f"Invalid candidate order in {case['case_id']}")
        first_actions[alternatives[0]["template_id"]] += 1
        for item in alternatives:
            mappings += 1
            resolved += item["template_id"] in template_ids
        rating = by_id[case["case_id"]]["scores"]
        if set(rating) != set("ABC") or any(type(v) is not int or v not in (0, 1, 2) for v in rating.values()):
            raise ValueError(f"Invalid semantic scores for {case['case_id']}")
        scores.update(rating.values())
        direct_first += rating["A"] == 2
        direct_any += 2 in rating.values()

    inventory = {
        "requests": len(cases), "contributors": metadata["contributors"],
        "templates": len(templates), "candidate_mappings": mappings,
        "resolved_template_mappings": resolved, "unique_first_actions": len(first_actions),
        "first_action_counts": dict(sorted(first_actions.items())),
        "identity_fields_in_release": False,
    }
    summary = {
        "n_requests": len(cases), "n_candidate_judgments": mappings,
        "first_candidate_directly_aligned": direct_first,
        "first_candidate_alignment_rate": direct_first / len(cases),
        "any_candidate_directly_aligned": direct_any,
        "any_candidate_alignment_rate": direct_any / len(cases),
        "no_fully_aligned_candidate": len(cases) - direct_any,
        "candidate_score_counts": {str(k): scores[k] for k in sorted(scores)},
        "evaluation_method": "single unblinded language-model semantic assessment",
        "independent_human_reference_labels": False,
        "rubric_sha256": hashlib.sha256((ROOT / "prompts/semantic_alignment.md").read_bytes()).hexdigest(),
    }
    (ROOT / "results").mkdir(exist_ok=True)
    write_json(ROOT / "results/intent_inventory.json", inventory)
    write_json(ROOT / "results/semantic_alignment_summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
