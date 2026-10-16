"""Recreate manuscript figures from the generated study outputs."""
from pathlib import Path
import json
import csv
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / 'src'))
from quant_core import terminal_return
r = json.loads((P / 'results/archive_replay.json').read_text())
s = r['spot_median']
x = np.linspace(-0.6, 0.4, 501)
st = s * (1 + x)
fig, ax = plt.subplots(figsize=(3.5, 2.3))
ax.tick_params(labelsize=7)
ax.plot(x * 100, x * 100, label='Unhedged stock', linestyle='--')
for c in sorted(r['candidates'], key=lambda c: c['strike']):
    y = terminal_return(s, st, 100, c['strike'], c['contracts'], 100, c['premium']) * 100
    ax.plot(x * 100, y, label=f"K={c['strike']:.0f}; premium ${c['premium']:,.0f}")
ax.set_xlabel('Underlying return at expiry (%)', fontsize=8)
ax.set_ylabel('Terminal P&L / stock notional (%)', fontsize=8)
ax.grid(alpha=0.2)
ax.legend(fontsize=6.6, loc='upper left', framealpha=0.95)
fig.tight_layout(pad=0.5)
for ext in ['pdf', 'png']:
    fig.savefig(P / f'figures/archive_payoffs.{ext}', dpi=180)
plt.close(fig)
rr = list(csv.DictReader((P / 'results/simulation_macro.csv').open()))
fig, ax = plt.subplots(figsize=(3.5, 2.3))
ax.tick_params(labelsize=7)
labels = {
    'unhedged': 'Unhedged',
    'one_95_put': '95% put\n= balanced',
    'one_ATM_put': 'ATM put',
    'legacy_delta_nearest': 'Legacy delta',
    'lowest_cost': 'Lowest cost',
    'strongest_protection': 'Strongest protection',
}
for v in rr:
    if v['policy'] == 'balanced':
        continue
    x = float(v['premium_pct'])
    y = -float(v['es5_pct'])
    ax.scatter([x], [y], s=18)
    offsets = {
        'unhedged': (3, 5),
        'one_95_put': (-8, 6),
        'one_ATM_put': (-2, 6),
        'legacy_delta_nearest': (-3, 7),
        'lowest_cost': (3, 5),
        'strongest_protection': (3, -1),
    }
    alignment = 'right' if v['policy'] == 'legacy_delta_nearest' else 'left'
    ax.annotate(
        labels[v['policy']],
        (x, y),
        xytext=offsets[v['policy']],
        textcoords='offset points',
        fontsize=6.6,
        ha=alignment,
    )
ax.set_xlabel('Premium / initial stock notional (%)', fontsize=8)
ax.set_ylabel('Lower-tail ES$_5$ magnitude (%)', fontsize=8)
ax.set_xlim(-0.5, 14.5)
ax.set_ylim(0, 32)
ax.grid(alpha=0.2)
fig.tight_layout(pad=0.5)
for ext in ['pdf', 'png']:
    fig.savefig(P / f'figures/simulation_tradeoffs.{ext}', dpi=180)
plt.close(fig)
lines = [
    '\\begin{tabular}{lrrr}',
    '\\toprule',
    'Policy & Premium (\\%) & ES$_{5}$ (\\%) & Upside (\\%)\\\\',
    '\\midrule',
]
for v in rr:
    label = {
        'balanced': 'Balanced (=95\\% put)',
        'one_95_put': 'One 95\\% put',
        'one_ATM_put': 'One ATM put',
        'legacy_delta_nearest': 'Legacy delta',
        'lowest_cost': 'Lowest cost',
        'strongest_protection': 'Strongest protection',
        'unhedged': 'Unhedged',
    }[v['policy']]
    lines.append(
        f"{label} & {float(v['premium_pct']):.2f} & {float(v['es5_pct']):.2f} & {float(v['upside_capture_pct']):.2f}\\\\",
    )
lines.extend(['\\bottomrule', '\\end{tabular}'])
(P / 'tables/simulation.tex').write_text('\n'.join(lines) + '\n')
print('Figures and current-simulation LaTeX table generated.')
