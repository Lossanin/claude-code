# ADR-0002: No LLM in the trading decision loop

## Status
Accepted

## Context
The directory skeleton this project follows (`agents/`, `llm/`,
`prompts/`, `evals/`) is a template for LLM-agent applications, and it
would be easy to read `agents/planner.py` and `llm/` and assume a model
is calling the shots on buy/sell decisions. It currently is not, and this
was a deliberate choice, not an oversight — using an LLM to autonomously
decide real trades adds a large, hard-to-bound risk surface (hallucinated
reasoning, prompt injection via market data or news text, non-determinism
during backtests) on top of money that's already at risk from the
strategy logic itself.

## Decision
- Trading decisions are made by deterministic, rule-based `Strategy`
  subclasses (`agents/strategies/`) — the same code path runs identically
  in backtest, paper, and live trading, and every decision is
  reproducible from the input bar.
- `src/tdxquant/llm/` and `src/tdxquant/prompts/` exist as placeholders,
  matching the requested skeleton, but nothing in the runtime imports
  them today.
- If a future strategy wants to consult a model (e.g. summarizing news
  sentiment as one input signal among several deterministic ones), it
  should: (a) treat the model's output as one more `Bar`-adjacent
  signal, not a direct order; (b) go through `llm/` for a client wrapper
  with explicit timeouts/retries; (c) be backtestable against recorded
  model outputs (a fixture), not live calls, so backtests stay
  deterministic and free.

## Consequences
- No API keys, rate limits, or non-determinism to manage in the current
  codebase.
- `evals/run_eval.py`'s pass/fail scoring is meaningful and reproducible
  — a backtest run gives the same numbers every time for the same data.
- Anyone extending this into a real LLM-agent should treat that as a
  significant, separately-reviewed architecture change (new ADR), not an
  incremental addition — see the "真正接入 LLM Agent" option that was
  explicitly declined when this restructure was scoped.
