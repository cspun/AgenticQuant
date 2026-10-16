# Reproducing the results

Run `python scripts/run_all.py` from the repository root after installing the pinned dependencies. The run stops at the first failed stage. The final verification compares regenerated numerical outputs with `expected/` using relative tolerance `1e-9` and absolute tolerance `1e-8`.

## Paper-to-artifact map

| Paper item | Command or implementation | Principal output |
|---|---|---|
| Figure 1: workflow architecture | TikZ source in `manuscript/main.tex` | Rendered during manuscript compilation |
| Table 1: decision contract | `Contract`, `Decision`, and documented interfaces in `src/quant_core.py` | Specification, not an empirical table |
| Table 2: evidence layers | `DATA_CARD.md` and `docs/EVALUATION.md` | Study/data descriptions |
| Section 6.1: template fit and semantic alignment | `python scripts/aggregate_intents.py` | `results/intent_inventory.json`, `results/semantic_alignment_summary.json` |
| Table 3: preliminary language comparison | `python scripts/aggregate_language_comparison.py` | `results/language_comparison_summary.json`; individual rows in `data/reference/language_comparison.csv` |
| Table 4: control checks | `python scripts/run_archive_tests.py` and `python -m pytest -q tests` | `results/constraint_grid_summary.json`, `results/mutation_tests.json` |
| Table 5: archived one-contract illustration | `python scripts/run_archive_tests.py` | `results/archive_replay.json` |
| Figure 2: archived payoff curves | `python scripts/make_figures.py` after archive and simulation runs | `figures/archive_payoffs.pdf` |
| Table 6: budget/loss trace | `python scripts/run_budget_trace.py` after archive replay | `results/budget_trace.json` |
| Table 7: simulated policy outcomes | `python scripts/run_simulation.py` | `results/simulation_macro.csv`, `results/simulation_cells.csv` |
| Figure 3: risk–cost comparison | `python scripts/make_figures.py` | `figures/simulation_tradeoffs.pdf` |
| Sensitivity and convergence | `python scripts/run_simulation.py` | `results/simulation_sensitivity.csv`, `results/simulation_convergence.csv` |
| Numerical regression checks | `python scripts/verify_results.py` after the full study | `results/reproduction_check.json` |

## Inputs and dependency order

`aggregate_intents.py` reads the public narrative and annotation files. It verifies unique case IDs, complete one-to-one joins, candidate order, score ranges, and template membership before computing counts. No original Excel workbook or identity mapping is needed.

`run_archive_tests.py` reads `data/market/options_snapshot.csv`, reconstructs a reference spot from cached deltas, evaluates the finite constraint grid, and records rejection reasons. Its comparison checker directly enumerates admissible pairs without calling the resolver or the resolver's terminal-loss helper. Both implementations use the same declared financial specification; agreement does not establish that the specification is universally correct.

`run_budget_trace.py` depends on archive replay because it uses the reconstructed spot. Its six counterfactual budgets and loss limits are researcher-defined, not additional responses from the eight narrative contributors.

`run_simulation.py` builds the synthetic option chain and generates terminal underlying prices from `configs/simulation.json`. The four asset archetypes are crossed with four regimes; each cell has 20,000 prices. Policies share a cell's outcome paths. The master seed is 27015; bootstrap sampling uses separately determined seeds documented in the script. The generated terminal arrays are stored in `data/generated/terminal_paths.npz`.

`make_figures.py` reads existing result files rather than rerunning models. The numerical data are deterministic under the declared environment; PDF timestamps and build metadata need not be byte-identical between runs.

## Expected financial outcomes

The seven macro-average rows should reproduce the reference CSVs. Rounded to two decimals, the unhedged ES is −27.70%, the 95%-strike and balanced policies both have ES −8.14% and premium 3.14%, and strongest protection has ES −3.00% and premium 8.00%. These are lower-tail returns under the fixed simulation, not realized investment results. The balanced and 95%-strike rows are intentionally identical; this is a reported result, not an implementation error.

## Reproducing versus extending

Keep released inputs and configurations unchanged to reproduce the paper. For a new experiment, copy a configuration, assign a new study identifier, and store outputs separately from the reference results. New model calls or additional professional annotations form a new evaluation and must not overwrite the recorded semantic ratings while retaining the old experiment label.

The prompt manifest states which text was used for assessment, which material is an archived reporting prompt, and which examples describe possible future integration. Only the saved aggregate historical language results can be reproduced here; unavailable model conversations are not reconstructed from guesses.
