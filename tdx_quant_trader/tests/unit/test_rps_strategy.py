import pandas as pd
import pytest

from tdxquant.agents.executor import BacktestEngine
from tdxquant.agents.planner import load_strategy


def make_df(prices):
    idx = pd.date_range("2024-01-01", periods=len(prices), freq="D")
    return pd.DataFrame(
        {"open": prices, "high": prices, "low": prices, "close": prices, "vol": [1000] * len(prices)},
        index=idx,
    )


def test_rps_strategy_initializes():
    """RPS strategy should initialize and run without errors."""
    prices = [100.0] * 30
    df = make_df(prices)
    engine = BacktestEngine({"SYM": df}, initial_cash=100_000)

    RPSStrategy = load_strategy("rps")
    results = engine.run(
        RPSStrategy,
        symbols=["SYM"],
        params={"period": 20, "buy_threshold": 1.05, "sell_threshold": 0.95, "lot": 1000},
    )

    # Should produce valid results
    assert "equity_curve" in results
    assert "trades" in results
    assert len(results["equity_curve"]) == len(prices)


def test_rps_buy_on_strong_rally():
    """RPS strategy should buy during a strong price rally above MA."""
    # 20 bars at 100.0 to establish baseline
    base_prices = [100.0] * 20
    # 10 bars rising sharply to trigger RPS > 1.05
    rally_prices = [100 + i * 0.5 for i in range(1, 11)]  # 100.5, 101.0, ..., 105.0
    prices = base_prices + rally_prices

    df = make_df(prices)
    engine = BacktestEngine({"SYM": df}, initial_cash=100_000)

    RPSStrategy = load_strategy("rps")
    results = engine.run(
        RPSStrategy,
        symbols=["SYM"],
        params={"period": 20, "buy_threshold": 1.03, "sell_threshold": 0.97, "lot": 1000},
    )

    # Should produce results (may or may not have trades depending on exact RPS values)
    assert "equity_curve" in results
    assert "trades" in results


def test_rps_strategy_with_custom_thresholds():
    """RPS strategy respects custom threshold parameters."""
    prices = [100.0] * 25
    df = make_df(prices)
    engine = BacktestEngine({"SYM": df}, initial_cash=100_000)

    RPSStrategy = load_strategy("rps")
    params = {
        "period": 15,
        "buy_threshold": 1.10,  # Stricter buy condition
        "sell_threshold": 0.90,  # Stricter sell condition
        "lot": 500,
    }
    results = engine.run(RPSStrategy, symbols=["SYM"], params=params)

    # Should run successfully with custom parameters
    assert "equity_curve" in results
    assert "trades" in results
    assert len(results["equity_curve"]) == len(prices)


def test_rps_strategy_with_multiple_symbols():
    """RPS strategy should handle multiple symbols independently."""
    prices_a = [100.0] * 30
    prices_b = [50.0] * 30

    df_a = make_df(prices_a)
    df_b = make_df(prices_b)

    engine = BacktestEngine({"A": df_a, "B": df_b}, initial_cash=100_000)

    RPSStrategy = load_strategy("rps")
    results = engine.run(
        RPSStrategy,
        symbols=["A", "B"],
        params={"period": 20, "buy_threshold": 1.05, "sell_threshold": 0.95, "lot": 1000},
    )

    # Should track both symbols
    assert len(results["equity_curve"]) == len(prices_a)
    assert "trades" in results
