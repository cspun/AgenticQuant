"""Archive replay, exhaustive constraint grid, handoff and mutation checks."""
from pathlib import Path
import sys
import json
import csv
import math
import itertools
import collections
import hashlib
from datetime import date
from dataclasses import replace, asdict
import numpy as np
from scipy.stats import norm
P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / 'src'))
from quant_core import Contract, Decision, bs_put, terminal_return, worst_terminal_loss, contract_errors, resolve, pareto_choices, validate_claims


def save(name, obj):
    (P / 'results' / name).write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')
raw = list(csv.DictReader((P / 'data/market/options_snapshot.csv').open()))
asof = '2026-05-22'
expiry = '2026-08-21'
T = (date.fromisoformat(expiry) - date.fromisoformat(asof)).days / 365
rate = 0.05
spots = [float(r['strike']) * math.exp(
    norm.ppf(float(r['delta']) + 1) * float(r['iv']) * math.sqrt(T) - (rate + float(r['iv']) ** 2 / 2) * T,
) for r in raw]
spot = float(np.median(spots))
contracts = [Contract(
    r['ticker'],
    'TSLA',
    float(r['strike']),
    r['expiry'],
    float(r['bid']),
    float(r['ask']),
    100,
    delta=float(r['delta']),
    provenance='archived_snapshot; timestamp absent; assumed multiplier',
) for r in raw]
d = Decision('TSLA', 100, asof, 91, 20000, 0.3, max_relative_spread=0.1)
res = resolve(d, contracts, spot)
save(
    'archive_replay.json',
    {
        'snapshot_date_status': '2026-05-22 is manuscript-reported, not stored in the CSV',
        'days_to_expiry': 91,
        'risk_free_rate_assumed': rate,
        'reconstructed_spots': spots,
        'spot_median': spot,
        'max_spot_difference': max(spots) - min(spots),
        'quote_rows': len(raw),
        'quote_timestamps_present': 0,
        'quote_sizes_present': 0,
        'contract_master_verification': 'not available',
        'candidates': res['candidates'],
        'cashflow_convention': 'Option outlay charged once; zero financing; P&L normalized by initial stock notional; not a mark-to-market backtest',
        'strict_quote_evidence_result': resolve(d, contracts, spot, True),
    },
)


def oracle(q, budget, losslim, mincov, spreadlim):
    """Independently enumerate admissible pairs without calling resolver helpers."""
    good = set()
    for c in contracts:
        for n in range(1, 1 + int(q // 100)):
            premium = n * 100 * c.ask
            min_value = min(n * 100, q) * c.strike - premium
            if n * 100 / q + 1e-12 >= mincov and premium <= budget + 1e-09 and (min_value / (q * spot) >= 1 - losslim - 1e-12) and ((c.ask - c.bid) / ((c.ask + c.bid) / 2) <= spreadlim + 1e-12):
                good.add((c.instrument_id, n))
    return good
rows = []
for idx, (q, b, l, m, s) in enumerate(
    itertools.product(
        [10, 100, 150, 200],
        [0, 3000, 3500, 4000, 5000, 10000],
        [0.05, 0.1, 0.2],
        [0.5, 0.8, 1.0],
        [0.005, 0.015, 0.03],
    ),
    1,
):
    dr = replace(d, shares=q, budget=b, max_terminal_loss=l, min_coverage=m, max_relative_spread=s)
    out = resolve(dr, contracts, spot)
    got = {(c['instrument_id'], c['contracts']) for c in out['candidates']}
    expected = oracle(q, b, l, m, s)
    nearest = min(contracts, key=lambda c: abs(c.strike - spot))
    naive = (nearest.instrument_id, math.ceil(q / 100))
    rows.append(
        {
            'case': idx,
            'shares': q,
            'budget': b,
            'loss_limit': l,
            'min_coverage': m,
            'max_relative_spread': s,
            'oracle_count': len(expected),
            'returned_count': len(got),
            'exact_match': got == expected,
            'false_positive_count': len(got - expected),
            'false_negative_count': len(expected - got),
            'nearest_strike_ceil_is_feasible': naive in expected,
        },
    )
with (P / 'results/constraint_grid.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
save(
    'constraint_grid_summary.json',
    {
        'constructed_requests': len(rows),
        'real_quote_rows_reused': 3,
        'exact_feasible_set_matches': sum((r['exact_match'] for r in rows)),
        'cases_with_at_least_one_feasible': sum((r['oracle_count'] > 0 for r in rows)),
        'cases_with_no_feasible': sum((r['oracle_count'] == 0 for r in rows)),
        'returned_candidates': sum((r['returned_count'] for r in rows)),
        'false_positive_candidates': sum((r['false_positive_count'] for r in rows)),
        'false_negative_candidates': sum((r['false_negative_count'] for r in rows)),
        'nearest_strike_ceil_feasible_cases': sum((r['nearest_strike_ceil_is_feasible'] for r in rows)),
        'interpretation': 'Designed software-control test, NOT 648 independent market observations or a predictive accuracy benchmark.',
    },
)
c = contracts[0]
mutations = [
    ('wrong_underlying', replace(c, underlying='MU')),
    ('wrong_type', replace(c, option_type='call')),
    ('wrong_strike', replace(c, strike=421)),
    ('expired', replace(c, expiry='2026-05-01')),
    ('negative_ask', replace(c, ask=-1)),
    ('crossed', replace(c, bid=40)),
    ('nonfinite_ask', replace(c, ask=float('nan'))),
    ('missing_identifier', replace(c, instrument_id='')),
    ('invalid_multiplier', replace(c, multiplier=0)),
    ('maturity_mismatch', replace(c, expiry='2026-09-18')),
]
mr = []
for name, mut in mutations:
    out = resolve(d, [mut], spot)
    mr.append({'mutation': name, 'rejected': not out['candidates'], 'reasons': out['rejections']})
record = res['candidates'][0]
claim_changes = {
    'instrument_id': 'INVENTED',
    'underlying': 'NVDA',
    'expiry': '2027-08-21',
    'contracts': 3,
    'multiplier': 10,
    'risk_units': 'USD',
    'provenance': 'LIVE_VERIFIED',
    'execution_status': 'READY_TO_TRADE',
    'strike': 430,
    'ask': 44.95,
    'premium': record['premium'] * 3,
    'notional_coverage': 3.0,
    'stress_return_minus30': -0.0001,
}
cr = [{'claim_field': k, 'detected': k in validate_claims(record, {**record, k: v})} for k, v in claim_changes.items()]
save(
    'mutation_tests.json',
    {
        'data_mutations': mr,
        'structured_claim_mutations': cr,
        'data_rejected': sum((x['rejected'] for x in mr)),
        'claims_detected': sum((x['detected'] for x in cr)),
        'correct_claims_pass': validate_claims(record, record) == [],
        'scope': 'Engineered unit mutations. Structured claims only; no assertion that arbitrary free prose is comprehensively checked.',
    },
)
handoffs = [
    {
        'case_id': 'intent_108',
        'source_fact': '10 TSLA shares; asks for options protection',
        'initial_status': 'NEEDS_CLARIFICATION',
        'missing': ['horizon', 'premium budget', 'acceptable residual loss'],
        'illustrative_completion': {
            'horizon_days': 91,
            'min_coverage': 0.8,
            'max_coverage': 1.0,
            'budget': 10000,
            'max_terminal_loss': 0.3,
        },
        'completion_is_human_confirmed': False,
        'result': resolve(replace(d, shares=10, min_coverage=0.8, budget=10000), contracts, spot)['status'],
    },
    {
        'case_id': 'intent_078',
        'source_fact': '200 MU shares; two-month protection',
        'result': 'NO_MATCHING_UNDERLYING_IN_ARCHIVE',
        'proxy_substitution_performed': False,
    },
    {
        'case_id': 'intent_082',
        'source_fact': '100 AMZN shares; interim decline and later recovery',
        'result': 'NO_MATCHING_UNDERLYING_IN_ARCHIVE',
        'proxy_substitution_performed': False,
    },
    {
        'case_id': 'intent_105',
        'source_fact': '10000 PDD shares; next earnings protection',
        'result': 'NO_MATCHING_UNDERLYING_IN_ARCHIVE',
        'proxy_substitution_performed': False,
    },
    {
        'case_id': 'intent_095',
        'source_fact': 'Pre-IPO restricted shares; early exit request',
        'result': 'UNSUPPORTED_SPECIALIST_ROUTE',
        'proxy_substitution_performed': False,
    },
    {
        'case_id': 'synthetic_complete_TSLA',
        'source_fact': 'Researcher-defined 100-share TSLA protective-put illustration',
        'result': res['status'],
        'candidate_count': len(res['candidates']),
        'human_confirmed': False,
        'live_execution_verified': False,
    },
]
save('handoff_traces.json', handoffs)
print(
    json.dumps(
        {
            'spot': spot,
            'grid_cases': len(rows),
            'exact_matches': sum((r['exact_match'] for r in rows)),
            'data_mutations_rejected': sum((x['rejected'] for x in mr)),
            'claims_mutations_detected': sum((x['detected'] for x in cr)),
        },
        indent=2,
    ),
)
