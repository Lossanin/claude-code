# fixtures/

Recorded/synthetic inputs for repeatable tests, so `tests/unit` never
needs a live TDX connection (that's what `tests/integration` is for).

Currently the fixture data is generated on the fly by
`evals/datasets/synthetic.py` (a deterministic, seeded OHLCV series)
rather than checked in as static files — see `tests/unit/test_scorer.py`
and `evals/run_eval.py --synthetic` for how it's used. Add recorded real
`MarketDataClient` responses here (e.g. as `.json`/`.csv`) if a test ever
needs to exercise actual pytdx response parsing without a live connection.
