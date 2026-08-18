"""Reserved for a future LLM client wrapper (retries, rate-limiting, timeouts).

The current trading engine is fully rule-based (see agents/planner.py) and
makes no LLM calls — this package is a placeholder for if/when a strategy
wants to consult a model, not something imported by the runtime today.
See docs/adr/0002-no-llm-in-decision-loop.md for the reasoning.
"""
