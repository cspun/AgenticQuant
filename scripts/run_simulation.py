"""Reproduce the fixed-regime static-hedging experiment reported in the paper."""
from pathlib import Path
import sys
import json
import csv
import hashlib
import math
from datetime import date, timedelta
from dataclasses import replace
import numpy as np
P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / 'src'))
from quant_core import Contract, Decision, bs_put, terminal_return, worst_terminal_loss, contract_errors, resolve, pareto_choices, validate_claims
C = json.loads((P / 'configs/simulation.json').read_text())
N = C['paths_per_cell']
T = C['horizon_days'] / 365
S = C['spot']
Q = C['shares']
M = C['multiplier']
asof = '2026-01-01'
exp = (date.fromisoformat(asof) + timedelta(days=C['horizon_days'])).isoformat()
base_dec = Decision(
    'SYNTH',
    Q,
    asof,
    C['horizon_days'],
    C['premium_budget_fraction'] * Q * S,
    C['max_terminal_loss'],
    max_relative_spread=0.1,
)

def chain(sig, ivscale=1, spread=None):
    """Construct the synthetic put chain from fixed pricing assumptions."""
    if spread is None:
        spread = C['total_proportional_spread']
    out = []
    for m in C['moneyness']:
        iv = sig * (1 + C['skew_slope'] * max(1 - m, 0)) * ivscale
        mid, delta = bs_put(S, m * S, T, C['rate'], iv)
        out.append(
            Contract(
                f'SYNTH-P-{m * S:g}',
                'SYNTH',
                m * S,
                exp,
                mid * (1 - spread / 2),
                mid * (1 + spread / 2),
                M,
                delta=delta,
                provenance='SYNTHETIC_BS_CHAIN_NOT_MARKET_DATA',
            ),
        )
    return out

def terminals(mu, sig, regime, rng):
    """Generate one cell of terminal underlying prices using its seeded generator."""
    if regime == 'GBM':
        return S * np.exp((mu - 0.5 * sig ** 2) * T + sig * np.sqrt(T) * rng.normal(size=N))
    if regime == 'VolShift':
        v = 1.5 * sig
        return S * np.exp((0.02 - 0.5 * v * v) * T + v * np.sqrt(T) * rng.normal(size=N))
    if regime == 'StochasticVariance':
        par = C['heston']
        dt = T / par['steps']
        v = np.full(N, sig * sig)
        ls = np.full(N, np.log(S))
        rho = par['rho']
        for _ in range(par['steps']):
            z1 = rng.normal(size=N)
            z2 = rng.normal(size=N)
            vp = np.maximum(v, 0)
            ls += (mu - 0.5 * vp) * dt + np.sqrt(vp * dt) * z1
            v += par['kappa'] * (sig * sig - vp) * dt + 1.2 * sig * np.sqrt(vp * dt) * (rho * z1 + np.sqrt(1 - rho * rho) * z2)
        return np.exp(ls)
    p = C['jump']
    nj = rng.poisson(p['annual_intensity'] * T, N)
    j = nj * p['log_jump_mean'] + np.sqrt(nj) * p['log_jump_sd'] * rng.normal(size=N)
    compensator = np.exp(p['log_jump_mean'] + 0.5 * p['log_jump_sd'] ** 2) - 1
    return S * np.exp(
        (mu - p['annual_intensity'] * compensator - 0.5 * sig * sig) * T + sig * np.sqrt(T) * rng.normal(size=N) + j,
    )

def es(r):
    """Return the mean of the lowest five percent of terminal return observations."""
    k = max(1, int(len(r) * 0.05))
    return float(np.partition(r, k - 1)[:k].mean())

def metrics(ret, unhedged):
    """Compute cell-level return, tail-risk and conditional protection metrics."""
    downside = unhedged < -0.1
    up = unhedged > 0.1
    return {
        'mean_pct': 100 * float(ret.mean()),
        'var5_pct': 100 * float(np.quantile(ret, 0.05)),
        'es5_pct': 100 * es(ret),
        'prob_loss20_pct': 100 * float((ret < -0.2).mean()),
        'protection_pp': 100 * float((ret[downside] - unhedged[downside]).mean()) if downside.any() else None,
        'upside_capture_pct': 100 * float(ret[up].mean() / unhedged[up].mean()) if up.any() else None,
    }
rows = []
stored = {}
selections = []
sensitivity = []
convergence = []
bootstrap_bycell = []
regimes = ['GBM', 'VolShift', 'StochasticVariance', 'NegativeJumps']
seedseq = np.random.SeedSequence(C['seed']).spawn(16)
for ai, (mu, sig) in enumerate(C['archetypes']):
    ch = chain(sig)
    rr = resolve(base_dec, ch, S)
    choices = pareto_choices(rr['candidates'])
    if len(choices) < 3:
        raise RuntimeError('base feasible choices missing')
    policies = {}
    for label in ['lowest_cost', 'balanced', 'strongest_protection']:
        cc = choices[label]
        policies[label] = (next((c for c in ch if c.instrument_id == cc['instrument_id'])), 1)
    c95 = next((c for c in ch if abs(c.strike - 0.95 * S) < 1e-08))
    catm = next((c for c in ch if abs(c.strike - S) < 1e-08))
    policies.update(
        {
            'one_95_put': (c95, 1),
            'one_ATM_put': (catm, 1),
            'legacy_delta_nearest': (c95, int(np.floor(Q / (abs(c95.delta) * M) + 0.5))),
        },
    )
    selections.append(
        {
            'archetype': ai + 1,
            'base_volatility': sig,
            'choices': choices,
            'all_candidates': rr['candidates'],
        },
    )
    for gi, reg in enumerate(regimes):
        st = terminals(mu, sig, reg, np.random.default_rng(seedseq[ai * 4 + gi]))
        stored[f'cell_{ai + 1}_{reg}'] = st
        un = st / S - 1
        allrets = {'unhedged': un}
        meta = {'unhedged': {'strike': None, 'contracts': 0, 'premium_pct': 0.0, 'coverage': 0.0}}
        for label, (c, n) in policies.items():
            cost = n * M * c.ask
            allrets[label] = terminal_return(S, st, Q, c.strike, n, M, cost)
            meta[label] = {
                'strike': c.strike,
                'contracts': n,
                'premium_pct': 100 * cost / (Q * S),
                'coverage': n * M / Q,
            }
        for label, ret in allrets.items():
            rows.append(
                {
                    'archetype': ai + 1,
                    'regime': reg,
                    'policy': label,
                    **meta[label],
                    **metrics(ret, un),
                },
            )
        brng = np.random.default_rng(C['seed'] + 10000 + ai * 4 + gi)
        deltas = []
        for b in range(C['bootstrap_repetitions']):
            ids = brng.integers(0, N, N)
            deltas.append(100 * (es(allrets['balanced'][ids]) - es(un[ids])))
        bootstrap_bycell.append(deltas)
        for n in [1000, 5000, 10000, N]:
            convergence.append(
                {
                    'archetype': ai + 1,
                    'regime': reg,
                    'paths': n,
                    'unhedged_es5_pct': 100 * es(un[:n]),
                    'balanced_es5_pct': 100 * es(allrets['balanced'][:n]),
                },
            )
    for ivscale in [0.9, 1.0, 1.1]:
        for spread in [0.0, 0.04, 0.08]:
            alt = pareto_choices(resolve(base_dec, chain(sig, ivscale, spread), S)['candidates'])
            sensitivity.append(
                {
                    'archetype': ai + 1,
                    'iv_scale': ivscale,
                    'spread': spread,
                    'balanced_strike': alt.get('balanced', {}).get('strike'),
                    'balanced_premium_fraction': alt.get('balanced', {}).get('premium_fraction'),
                },
            )
keys = [
    'premium_pct',
    'mean_pct',
    'var5_pct',
    'es5_pct',
    'prob_loss20_pct',
    'protection_pp',
    'upside_capture_pct',
]
macro = []
for label in [
    'unhedged',
    'one_95_put',
    'one_ATM_put',
    'legacy_delta_nearest',
    'lowest_cost',
    'balanced',
    'strongest_protection',
]:
    rr = [r for r in rows if r['policy'] == label]
    macro.append({'policy': label, **{k: float(np.mean([r[k] for r in rr])) for k in keys}})
for name, data in [
    ('simulation_cells.csv', rows),
    ('simulation_macro.csv', macro),
    ('simulation_sensitivity.csv', sensitivity),
    ('simulation_convergence.csv', convergence),
]:
    with (P / 'results' / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=data[0].keys())
        w.writeheader()
        w.writerows(data)
(P / 'results/simulation_selections.json').write_text(json.dumps(selections, indent=2) + '\n')
np.savez_compressed(P / 'data/generated/terminal_paths.npz', **stored)
boot = np.mean(np.array(bootstrap_bycell), axis=0)
report = {
    'study_id': C['study_id'],
    'terminal_paths': N * 16,
    'cells': 16,
    'paths_per_cell': N,
    'paired_balanced_minus_unhedged_es5_improvement_pp': next((r['es5_pct'] for r in macro if r['policy'] == 'balanced')) - next((r['es5_pct'] for r in macro if r['policy'] == 'unhedged')),
    'conditional_bootstrap_percentile_interval_pp': list(map(float, np.quantile(boot, [0.025, 0.975]))),
    'interpretation': 'Monte Carlo uncertainty conditional on the 16 fixed synthetic cells and pricing assumptions; not live performance, human validation, or alpha.',
    'config_sha256': hashlib.sha256((P / 'configs/simulation.json').read_bytes()).hexdigest(),
    'study_method': 'two_objective_static_hedging',
}
(P / 'results/simulation_summary.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
print('\nMACRO')
print(json.dumps(macro, indent=2))
