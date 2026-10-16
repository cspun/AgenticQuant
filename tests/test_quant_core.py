from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from quant_core import Contract, Decision, bs_put, terminal_return, worst_terminal_loss, contract_errors, resolve, pareto_choices, validate_claims
from dataclasses import replace
import numpy as np


def fixture():
    c = Contract(
        'SYN-P-100',
        'SYN',
        100.0,
        '2026-04-01',
        4.9,
        5.0,
        100,
        delta=-0.5,
        provenance='synthetic_test',
    )
    d = Decision('SYN', 100, '2026-01-01', 90, 1000.0, 0.1)
    return (c, d)


def test_premium_once():
    assert abs(float(terminal_return(100, 100, 100, 100, 1, 100, 500)) + 0.05) < 1e-12


def test_full_notional_floor():
    assert np.allclose(terminal_return(100, np.array([0, 50, 99, 100]), 100, 100, 1, 100, 500), -0.05)


def test_overcoverage_minimum_is_at_strike():
    ret = terminal_return(100, np.linspace(0, 200, 401), 100, 100, 3, 100, 1500)
    assert abs(ret.min() + 0.15) < 1e-12
    assert abs(worst_terminal_loss(100, 100, 100, 3, 100, 1500) - 0.15) < 1e-12


def test_ten_share_case_fails_closed():
    c, d = fixture()
    out = resolve(replace(d, shares=10), [c], 100.0)
    assert out['status'] == 'NO_FEASIBLE_CANDIDATE'


def test_full_case_passes_archive_only():
    c, d = fixture()
    out = resolve(d, [c], 100.0)
    assert len(out['candidates']) == 1 and out['execution_status'] == 'UNVERIFIED_NOT_AUTHORIZED'


def test_budget_monotonicity():
    c, d = fixture()
    counts = [len(resolve(replace(d, budget=b), [c], 100.0)['candidates']) for b in [0, 499, 500, 1000]]
    assert counts == [0, 0, 1, 1]


def test_loss_monotonicity():
    c, d = fixture()
    counts = [len(resolve(replace(d, max_terminal_loss=x), [c], 100.0)['candidates']) for x in [0.01, 0.049, 0.05, 0.1]]
    assert counts == [0, 0, 1, 1]


def test_incomplete_is_not_confirmed():
    c, d = fixture()
    assert resolve(replace(d, budget=None), [c], 100.0)['status'] == 'NEEDS_CLARIFICATION'


def test_wrong_underlying_no_proxy():
    c, d = fixture()
    assert not resolve(replace(d, underlying='OTHER'), [c], 100.0)['candidates']


def test_missing_quote_evidence_no_execution():
    c, d = fixture()
    assert not resolve(d, [c], 100.0, strict_quote_evidence=True)['candidates']


def test_claim_unit_mutation():
    c, d = fixture()
    r = resolve(d, [c], 100.0)['candidates'][0]
    assert validate_claims(r, {**r, 'risk_units': 'USD'}) == ['risk_units']


def test_rounding_requires_recost():
    c, d = fixture()
    r = resolve(d, [c], 100.0)['candidates'][0]
    assert validate_claims(r, {**r, 'contracts': 3}) == ['contracts']


def test_bs_put_parity_bounds():
    p, delta = bs_put(100, 100, 0.25, 0.03, 0.2)
    assert 0 < p < 100 and -1 < delta < 0


def test_pareto_policy_keeps_feasibility():
    c, d = fixture()
    r = resolve(d, [c], 100.0)['candidates']
    p = pareto_choices(r)
    assert p['balanced'] in r


def test_no_new_product_from_bad_input():
    c, d = fixture()
    assert not resolve(d, [replace(c, ask=float('nan'))], 100.0)['candidates']


def test_missing_loss_limit_requires_clarification():
    c, d = fixture()
    assert resolve(replace(d, max_terminal_loss=None), [c], 100.0)['status'] == 'NEEDS_CLARIFICATION'


def test_bad_encoded_date_is_rejected_without_crashing():
    c, d = fixture()
    c = replace(c, instrument_id='SYN261301P00100000')
    assert not resolve(d, [c], 100.0)['candidates']


def test_omitted_material_claim_is_detected():
    c, d = fixture()
    r = resolve(d, [c], 100.0)['candidates'][0]
    claims = dict(r)
    del claims['premium']
    assert 'missing:premium' in validate_claims(r, claims)
