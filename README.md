# AgentQuant

Companion artifact for **AgentQuant: A Guardrailed Agentic Workflow for Financial Decision Formulation, Instrument Selection, and Risk-Aware Recommendation**.

AgentQuant separates a financial request into a structured decision, a finite set of admissible instruments and quantities, and a risk–cost comparison. This artifact implements the paper's offline protective-put study and releases its de-identified practitioner corpus. It does not connect to a broker or issue orders.

## Reproduce the study

Use Python 3.11 or later. The tested dependency versions are pinned in `requirements.txt`.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/run_all.py
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1` instead. Run commands from the repository root. After dependency installation, the study runs offline without API keys, network access, or paid model calls.

The full command runs 18 unit tests, validates and summarizes the corpus, aggregates the preliminary language-comparison counts, executes the 648-case constraint grid and mutation checks, evaluates six budget/loss scenarios, generates 320,000 terminal prices across 16 simulation cells, redraws the figures, and compares the numerical outputs with the supplied reference results. Execution records are written to `provenance/`; failed stages stop the run.

For a first check without the Monte Carlo study:

```bash
python scripts/run_all.py --quick
```

The quick run does not regenerate simulation results or figures. Run the full command before treating the artifact as reproduced.

## What is included

| Location | Contents |
|---|---|
| `data/intents/` | 108 practitioner-written narratives, ranked candidate actions, 57 templates, saved semantic annotations, and dataset metadata |
| `data/market/` | Three archived TSLA put records and a separate description of inferred/assumed inputs |
| `data/reference/` | Preliminary language-comparison aggregate counts and their collection scope |
| `configs/` | Simulation parameters, capability definitions, and the constraint-grid specification |
| `src/quant_core.py` | Contract and decision objects, feasibility checks, terminal payoff, Pareto selection, and claim validation |
| `scripts/` | Reproduction commands and result verification |
| `tests/` | The 18 numerical/control tests reported in the paper |
| `prompts/` | Semantic-assessment rubric, archived report-prompt construction, and labelled integration examples |
| `results/`, `figures/`, `tables/` | Reproducible numerical outputs and plotting artifacts |
| `expected/` | Reference numerical results used by the verification command |
| `manuscript/` | Eight-page anonymous manuscript, bibliography, figures, and build command |

Read [REPRODUCING.md](REPRODUCING.md) for the table-to-command mapping, [DATA_CARD.md](DATA_CARD.md) for the corpus description, and [docs/EVALUATION.md](docs/EVALUATION.md) for definitions and limitations.

## Main checks

A successful reference run gives the following results:

| Check | Reference result |
|---|---:|
| Narrative records / templates / candidate mappings | 108 / 57 / 324 |
| Candidate mappings resolving to a template | 324 / 324 |
| First candidate rated directly aligned | 90 / 108 |
| At least one candidate rated directly aligned | 96 / 108 |
| Exact feasible-set agreement with separate enumeration | 648 / 648 |
| Requests with at least one feasible candidate | 60 / 648 |
| Correct empty-set outcomes | 588 / 588 |
| Data faults rejected / structured-claim faults detected | 10 / 10 and 13 / 13 |
| Core unit tests | 18 passed |
| Simulated terminal prices | 320,000 in 16 fixed cells |

The semantic rates are summaries of the saved **AI rubric ratings**, not employee acceptance labels. The narratives themselves were written by eight employees of an industry partner. The numerical simulation is a controlled illustration, not an options backtest or a return forecast.

## Reproduction boundaries

The released scripts reproduce the numerical study and aggregation of recorded language results. They do not regenerate the original conversational model outputs: exact historical model snapshots, all original prompts, and raw replies are not available. Within-case A/B/C ordering is preserved, while corpus order and case identifiers have been changed for de-identification. No contributor names, original workbook, identity crosswalk, or contributor-level grouping is included.

The protective-put analysis uses premium charged once, zero financing cost, and terminal P&L normalized by initial stock notional. Its loss bound is not an interim drawdown bound. Missing quote timestamps and displayed sizes prevent the archived catalogue from establishing executable prices.

## Build the paper

```bash
python manuscript/build.py
```

This requires a local TeX installation. It does not run the experiments. Replace `\repositorylink` in `manuscript/main.tex` with the anonymous repository URL before submission. The numerical study can be reproduced without installing LaTeX.
