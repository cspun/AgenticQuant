"""Six declared counterfactual specifications; not new company responses."""
from pathlib import Path
from dataclasses import replace
import json
import csv
import sys
P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / 'src'))
from quant_core import Contract, Decision, resolve, pareto_choices
archive = json.loads((P / 'results/archive_replay.json').read_text())
spot = archive['spot_median']
raw = list(csv.DictReader((P / 'data/market/options_snapshot.csv').open()))
contracts = [Contract(
    r['ticker'],
    'TSLA',
    float(r['strike']),
    r['expiry'],
    float(r['bid']),
    float(r['ask']),
    100,
    delta=float(r['delta']),
    provenance='archived_snapshot; reconstructed illustration; execution unverified',
) for r in raw]
base = Decision('TSLA', 100, '2026-05-22', 91, 5000, 0.1, max_relative_spread=0.03)
rows = []
for budget, limit in [(3000, 0.1), (3500, 0.1), (4000, 0.1), (5000, 0.1), (4000, 0.08), (5000, 0.08)]:
    out = resolve(replace(base, budget=budget, max_terminal_loss=limit), contracts, spot)
    selected = pareto_choices(out['candidates'])
    rows.append(
        {
            'budget_usd': budget,
            'terminal_loss_limit_pct': 100 * limit,
            'feasible_strikes': sorted((c['strike'] for c in out['candidates'])),
            'balanced_strike': selected.get('balanced', {}).get('strike'),
            'status': out['status'],
            'human_confirmed': False,
            'specification_origin': 'researcher_defined_counterfactual',
        },
    )
expected = [[], [410.0], [410.0, 420.0], [410.0, 420.0, 430.0], [], [430.0]]
assert [r['feasible_strikes'] for r in rows] == expected
(P / 'results/budget_trace.json').write_text(json.dumps(rows, indent=2) + '\n')
print(json.dumps(rows, indent=2))
