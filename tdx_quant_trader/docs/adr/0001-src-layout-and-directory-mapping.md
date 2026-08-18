# ADR-0001: src-layout, and mapping trading concepts onto an agent-shaped skeleton

## Status
Accepted

## Context
The project was restructured from a flat `tdxquant/` package into a
generic agent-project skeleton (`src/<pkg>/{agents,tools,prompts,schemas,
memory,llm,observability}`, `evals/`, `tests/{unit,integration,fixtures}`,
`docs/adr/`). That skeleton's folder names (`agents/`, `tools/`, `evals/`)
come from LLM-agent projects and don't have obvious 1:1 equivalents in a
rule-based quant trading toolkit. We needed a concrete mapping.

## Decision
- `src/tdxquant/agents/planner.py` — the `Strategy` base class + registry.
  A strategy is the thing that *decides* what to trade, i.e. the planner.
- `src/tdxquant/agents/strategies/` — concrete strategies (ma_cross,
  rsi_reversion), analogous to concrete planner implementations.
- `src/tdxquant/agents/executor.py` — `BacktestEngine`, which *carries
  out* a planner's decisions against historical data. It doubles as the
  in-memory "broker" the planner trades against.
- `src/tdxquant/tools/` — everything that does real I/O: fetching market
  data over the network (`market_data.py`), and the two live/paper
  execution backends (`paper_broker.py`, `tdx_live_broker.py`). These are
  "executors" too, in the live-trading sense, but live under `tools/`
  because — like an agent's tools — they're the side-effecting operations
  a planner's decisions get routed through, not pure in-memory logic.
- `src/tdxquant/memory/storage.py` — SQLite persistence of klines, trades,
  and equity curves. This is literally what "memory" means in the
  template: durable state a run resumes from.
- `src/tdxquant/schemas/` — pydantic models (`Bar`, `Quote`, `Trade`,
  `EquityPoint`, `StrategyParams`) as structured contracts at I/O
  boundaries, matching the template's "结构化输出的契约" intent.
- `src/tdxquant/observability/` — logging setup and performance metrics
  (`total_return`, `max_drawdown`, `sharpe_ratio`, ...), used for both
  post-hoc backtest reporting and live paper/live trading monitoring.
- `evals/` — a backtest run *is* an eval: a strategy (the thing under
  test) scored against historical data (the dataset) by pass/fail
  thresholds (the scorer). See ADR-0003.
- `src/tdxquant/llm/`, `src/tdxquant/prompts/` — present but empty. See
  ADR-0002.

## Consequences
- Someone coming from an LLM-agent codebase recognizes the shape
  immediately, even though no LLM is involved.
- The mapping is a metaphor, not a perfect fit — e.g. "tools" here means
  "things with side effects", not "functions an LLM calls by name with a
  JSON schema". Read ADR-0002 before assuming otherwise.
- `evals/`, `tests/`, `docs/`, and `scripts/` sit outside `src/` and are
  not part of the installable wheel (see `pyproject.toml`
  `[tool.hatch.build.targets.wheel] packages = ["src/tdxquant"]`); they're
  dev-time tooling, not runtime dependencies of the package.
