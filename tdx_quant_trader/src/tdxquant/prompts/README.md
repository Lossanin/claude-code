# prompts/

Reserved for prompt templates (`.md` / `.j2`), kept separate from code so
they can be reviewed and iterated on like copy rather than buried in
Python strings.

Currently empty: the bundled strategies (`agents/strategies/`) are
rule-based and don't call an LLM, so there's nothing to prompt yet. See
`docs/adr/0002-no-llm-in-decision-loop.md`.
