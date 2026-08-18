# ADR-0003: Backtesting is the eval

## Status
Accepted

## Context
The requested skeleton calls out `evals/` as "agent 项目必备" (a must-have
for agent projects): a dataset, a scorer, and a runner that judges the
system under test. Quant strategies already have a direct equivalent of
that: running a strategy over historical data and judging the result
against performance thresholds is exactly a backtest.

## Decision
- `evals/scorers/strategy_scorer.py` wraps
  `observability/metrics.calc_metrics` with a `Thresholds` dataclass
  (`min_sharpe`, `max_drawdown_floor`, `min_win_rate`, `min_trades`) and
  produces a `ScoreResult` with a `passed: bool` verdict — the same shape
  as an LLM-eval scorer judging a completion.
- `evals/datasets/synthetic.py` generates a deterministic, seeded OHLCV
  series (trend up then down) so `evals/run_eval.py --synthetic` and
  `tests/unit/test_scorer.py` never need a live TDX connection or
  network access. Real datasets come from `memory/storage.py` (populated
  via `scripts/fetch_history.py` / `tdxquant fetch`), the same way a
  real-market backtest always has.
- `evals/run_eval.py` is the CLI runner: load a dataset (real or
  synthetic), run `agents/executor.BacktestEngine`, score the result,
  print a pass/fail report, and exit non-zero on failure — usable as a
  CI gate on strategy changes.
- `src/tdxquant/main.py`'s `backtest` subcommand stays separate: it's for
  quick, informal runs during development (just the metrics, no
  threshold judgment), while `evals/run_eval.py` is for the formal,
  scored check.

## Consequences
- "Does this strategy still pass its eval?" is a real, answerable,
  scriptable question — useful before merging a strategy change or
  tuning parameters.
- Default thresholds in `Thresholds` are deliberately loose sanity
  checks, not investment advice; tune them per strategy before trusting
  the verdict for anything that matters.
- A strategy passing its eval is a backtest result on possibly-unrealistic
  fill/slippage assumptions (see `agents/executor.py`'s docstring) — it is
  not a guarantee of live performance.
