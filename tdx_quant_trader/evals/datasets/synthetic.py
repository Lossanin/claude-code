"""A small deterministic synthetic OHLCV dataset generator.

Real market data requires a live TDX connection (see scripts/fetch_history.py
+ memory/storage.py), which isn't available in every environment (CI,
offline dev, this sandbox). This gives evals/run_eval.py — and
tests/fixtures — something repeatable to run a strategy against without
a network dependency.
"""
import numpy as np
import pandas as pd


def make_trend_reversal_series(
    symbol: str = "SYNTH",
    start: str = "2024-01-01",
    n_up: int = 60,
    n_down: int = 60,
    start_price: float = 10.0,
    daily_return: float = 0.01,
    seed: int = 42,
) -> pd.DataFrame:
    """A rising trend followed by a falling one, plus small noise — enough
    to trigger both entries and exits in the bundled trend/reversion
    strategies, deterministically (fixed seed)."""
    rng = np.random.default_rng(seed)
    n = n_up + n_down
    idx = pd.bdate_range(start, periods=n)

    returns = np.concatenate(
        [
            np.full(n_up, daily_return) + rng.normal(0, 0.002, n_up),
            np.full(n_down, -daily_return) + rng.normal(0, 0.002, n_down),
        ]
    )
    close = start_price * np.cumprod(1 + returns)
    open_ = np.concatenate([[start_price], close[:-1]])
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.005, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.005, n))
    vol = rng.integers(10_000, 100_000, n).astype(float)

    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "vol": vol, "amount": vol * close},
        index=idx,
    )
    df.index.name = "datetime"
    return df
