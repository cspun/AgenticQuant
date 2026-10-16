"""Offline protective-put reference implementation for an illustrative study.

No network, brokerage, live quote, or LLM access. All returns are terminal
P&L / initial stock notional; option premium is charged once, with zero financing
cost in this declared convention. Cashflows at intermediate horizons are not
valued. Real execution is never certified by this module.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import Optional
import math
import re
import numpy as np
from scipy.stats import norm


@dataclass(frozen=True)
class Contract:
    instrument_id: str
    underlying: str
    strike: float
    expiry: str
    bid: float
    ask: float
    multiplier: int
    option_type: str = 'put'
    delta: Optional[float] = None
    quote_timestamp: Optional[str] = None
    ask_size: Optional[int] = None
    provenance: str = 'unverified_archive'


@dataclass(frozen=True)
class Decision:
    underlying: str
    shares: int
    as_of: str
    horizon_days: int
    budget: float
    max_terminal_loss: float
    min_coverage: float = 1.0
    max_coverage: float = 1.0
    max_relative_spread: float = 0.05
    maturity_tolerance_days: int = 0
    route: str = 'protective_put'


def bs_put(spot: float, strike: float, t: float, rate: float, sigma: float):
    """Return the Black-Scholes put premium per share and spot delta.

    Inputs are positive spot, strike, year fraction and volatility; rate is annual.
    The pricing convention assumes zero dividends.
    """
    if min(spot, strike, t, sigma) <= 0:
        raise ValueError('positive spot/strike/time/volatility required')
    d1 = (math.log(spot / strike) + (rate + sigma * sigma / 2) * t) / (sigma * math.sqrt(t))
    d2 = d1 - sigma * math.sqrt(t)
    price = strike * math.exp(-rate * t) * norm.cdf(-d2) - spot * norm.cdf(-d1)
    delta = norm.cdf(d1) - 1
    return (float(price), float(delta))


def terminal_return(spot0: float, spot_terminal, shares: int, strike: float, n: int, multiplier: int, premium: float):
    """Calculate terminal P&L divided by the initial stock notional.

    The supplied premium is the total cash outlay, charged exactly once.
    No financing, intermediate liquidation or mark-to-market returns are included.
    """
    st = np.asarray(spot_terminal, dtype=float)
    return (shares * (st - spot0) + n * multiplier * np.maximum(strike - st, 0) - premium) / (shares * spot0)


def worst_terminal_loss(spot0, shares, strike, n, multiplier, premium):
    """Return the exact worst terminal loss over nonnegative underlying prices.

    The minimum portfolio value is at zero under partial/full notional coverage
    and at the strike under overcoverage. The result uses stock-notional units.
    """
    min_wealth = min(shares, n * multiplier) * strike - premium
    return 1 - min_wealth / (shares * spot0)


def contract_errors(c: Contract, d: Decision):
    """Check a contract against the decision and return explicit rejection reasons.

    Encoded option symbols are reconciled only when they match the supported
    OCC-like pattern. Quote completeness is not a live-execution guarantee.
    """
    errors = []
    if c.underlying != d.underlying:
        errors.append('WRONG_UNDERLYING')
    if c.option_type != 'put':
        errors.append('WRONG_OPTION_TYPE')
    if not c.instrument_id:
        errors.append('MISSING_IDENTIFIER')
    vals = [c.bid, c.ask, c.strike]
    if not all((isinstance(v, (int, float)) and math.isfinite(v) for v in vals)):
        errors.append('NONFINITE_QUOTE_OR_STRIKE')
        return errors
    if c.ask <= 0 or c.bid < 0 or c.strike <= 0:
        errors.append('INVALID_QUOTE_OR_STRIKE')
    if c.bid > c.ask:
        errors.append('CROSSED_QUOTE')
    if not isinstance(c.multiplier, int) or c.multiplier <= 0:
        errors.append('INVALID_MULTIPLIER')
    try:
        days = (date.fromisoformat(c.expiry) - date.fromisoformat(d.as_of)).days
        if days <= 0:
            errors.append('EXPIRED')
        if abs(days - d.horizon_days) > d.maturity_tolerance_days:
            errors.append('MATURITY_MISMATCH')
    except (ValueError, TypeError):
        errors.append('INVALID_DATE')
    m = re.fullmatch('([A-Z]+)(\\d{6})([PC])(\\d{8})', c.instrument_id)
    if m:
        try:
            exp = date(2000 + int(m[2][:2]), int(m[2][2:4]), int(m[2][4:6])).isoformat()
            if m[1] != c.underlying or exp != c.expiry or m[3] != 'P' or (abs(int(m[4]) / 1000 - c.strike) > 1e-09):
                errors.append('IDENTIFIER_SPEC_MISMATCH')
        except ValueError:
            errors.append('INVALID_IDENTIFIER_DATE')
    return errors


def resolve(d: Decision, contracts: list[Contract], spot: float, strict_quote_evidence=False):
    """Enumerate integer-sized protective puts that pass every hard guard.

    Results separate missing inputs, unsupported routes and empty feasible sets.
    Strict quote evidence requires timestamps and sufficient displayed size;
    passing these checks never grants authority to trade.
    """
    required = ['underlying', 'shares', 'as_of', 'horizon_days', 'budget', 'max_terminal_loss']
    missing = [k for k in required if getattr(d, k) is None or getattr(d, k) == '']
    if missing:
        return {
            'status': 'NEEDS_CLARIFICATION',
            'missing': missing,
            'candidates': [],
            'rejections': [],
            'execution_status': 'NOT_AUTHORIZED',
        }
    if d.route != 'protective_put':
        return {
            'status': 'UNSUPPORTED_ROUTE',
            'candidates': [],
            'rejections': [],
            'execution_status': 'NOT_AUTHORIZED',
        }
    if not (isinstance(d.shares, int) and d.shares > 0 and math.isfinite(spot) and (spot > 0)):
        return {
            'status': 'INVALID_DECISION',
            'candidates': [],
            'rejections': [],
            'execution_status': 'NOT_AUTHORIZED',
        }
    if d.budget is None or d.horizon_days is None:
        return {
            'status': 'NEEDS_CLARIFICATION',
            'candidates': [],
            'rejections': [],
            'execution_status': 'NOT_AUTHORIZED',
        }
    if not (math.isfinite(d.budget) and d.budget >= 0 and (0 <= d.min_coverage <= d.max_coverage <= 1) and (0 <= d.max_terminal_loss <= 1)):
        return {
            'status': 'INVALID_DECISION',
            'candidates': [],
            'rejections': [],
            'execution_status': 'NOT_AUTHORIZED',
        }
    candidates = []
    rejects = []
    for c in contracts:
        errs = contract_errors(c, d)
        if strict_quote_evidence:
            if not c.quote_timestamp:
                errs.append('MISSING_QUOTE_TIMESTAMP')
            if c.ask_size is None:
                errs.append('MISSING_DISPLAYED_SIZE')
        if errs:
            rejects.append({'instrument': c.instrument_id, 'reasons': sorted(set(errs))})
            continue
        mid = (c.ask + c.bid) / 2
        rs = (c.ask - c.bid) / mid
        nmax = int(math.floor(d.max_coverage * d.shares / c.multiplier + 1e-12))
        if nmax < 1:
            rejects.append(
                {
                    'instrument': c.instrument_id,
                    'reasons': ['NO_POSITIVE_INTEGER_WITHIN_COVERAGE_CAP'],
                },
            )
        for n in range(1, nmax + 1):
            cov = n * c.multiplier / d.shares
            cost = n * c.multiplier * c.ask
            loss = worst_terminal_loss(spot, d.shares, c.strike, n, c.multiplier, cost)
            why = []
            if cov < d.min_coverage - 1e-12:
                why.append('INSUFFICIENT_NOTIONAL_COVERAGE')
            if cost > d.budget + 1e-09:
                why.append('PREMIUM_BUDGET')
            if loss > d.max_terminal_loss + 1e-12:
                why.append('TERMINAL_LOSS_LIMIT')
            if rs > d.max_relative_spread + 1e-12:
                why.append('RELATIVE_SPREAD')
            if strict_quote_evidence and c.ask_size is not None and (n > c.ask_size):
                why.append('INSUFFICIENT_DISPLAYED_SIZE')
            if why:
                rejects.append({'instrument': c.instrument_id, 'n': n, 'reasons': why})
                continue
            candidates.append(
                {
                    'instrument_id': c.instrument_id,
                    'underlying': c.underlying,
                    'expiry': c.expiry,
                    'strike': c.strike,
                    'contracts': n,
                    'multiplier': c.multiplier,
                    'ask': c.ask,
                    'premium': cost,
                    'premium_fraction': cost / (d.shares * spot),
                    'notional_coverage': cov,
                    'worst_terminal_loss': loss,
                    'stress_return_minus30': float(
                        terminal_return(
                            spot,
                            0.7 * spot,
                            d.shares,
                            c.strike,
                            n,
                            c.multiplier,
                            cost,
                        ),
                    ),
                    'upside_return_plus20': float(
                        terminal_return(
                            spot,
                            1.2 * spot,
                            d.shares,
                            c.strike,
                            n,
                            c.multiplier,
                            cost,
                        ),
                    ),
                    'relative_spread': rs,
                    'delta': c.delta,
                    'provenance': c.provenance,
                    'execution_status': 'UNVERIFIED_NOT_AUTHORIZED',
                    'risk_units': 'fraction_of_initial_stock_notional',
                },
            )
    return {
        'status': 'ARCHIVE_ANALYSIS_FEASIBLE' if candidates else 'NO_FEASIBLE_CANDIDATE',
        'candidates': candidates,
        'rejections': rejects,
        'execution_status': 'UNVERIFIED_NOT_AUTHORIZED',
    }


def pareto_choices(candidates):
    """Select lowest-cost, balanced and strongest-protection Pareto alternatives.

    The balanced policy minimizes the maximum normalized distance to the cost/loss
    ideal. Ties use premium and instrument identifier. Feasibility is unchanged.
    """
    if not candidates:
        return {}
    f = np.array([[c['premium_fraction'], c['worst_terminal_loss']] for c in candidates])
    front = [i for i in range(len(f)) if not any(
        (np.all(f[j] <= f[i] + 1e-12) and np.any(f[j] < f[i] - 1e-12) for j in range(len(f)) if j != i),
    )]
    fp = f[front]
    span = np.maximum(fp.max(0) - fp.min(0), 1e-12)
    distance = ((fp - fp.min(0)) / span).max(1)
    best = sorted(
        range(len(front)),
        key=lambda j: (distance[j], fp[j, 0], candidates[front[j]]['instrument_id']),
    )[0]
    return {
        'lowest_cost': candidates[min(front, key=lambda i: f[i, 0])],
        'balanced': candidates[front[best]],
        'strongest_protection': candidates[min(front, key=lambda i: f[i, 1])],
        'pareto_ids': [candidates[i]['instrument_id'] for i in front],
    }


def validate_claims(record, claims):
    """Check material structured claims against one canonical calculation record.

    Exact categorical checks and numerical tolerances do not validate arbitrary
    free-form interpretations or investment suitability.
    """
    issues = []
    required = [
        'instrument_id',
        'underlying',
        'expiry',
        'contracts',
        'multiplier',
        'risk_units',
        'provenance',
        'execution_status',
        'strike',
        'ask',
        'premium',
        'notional_coverage',
        'stress_return_minus30',
    ]
    issues.extend(('missing:' + k for k in required if k not in claims))
    for k in [
        'instrument_id',
        'underlying',
        'expiry',
        'contracts',
        'multiplier',
        'risk_units',
        'provenance',
        'execution_status',
    ]:
        if k in claims and claims[k] != record[k]:
            issues.append(k)
    for k in ['strike', 'ask', 'premium', 'notional_coverage', 'stress_return_minus30']:
        if k in claims and (not isinstance(claims[k], (int, float)) or not math.isclose(claims[k], record[k], rel_tol=1e-08, abs_tol=1e-08)):
            issues.append(k)
    return issues
