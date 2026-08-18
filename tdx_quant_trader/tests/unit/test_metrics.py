import pandas as pd

from tdxquant.observability.metrics import (
    max_drawdown,
    profit_loss_ratio,
    total_return,
    win_rate,
)


def test_total_return():
    idx = pd.date_range("2024-01-01", periods=3, freq="D")
    equity = pd.Series([100.0, 110.0, 121.0], index=idx)
    assert abs(total_return(equity) - 0.21) < 1e-9


def test_max_drawdown():
    idx = pd.date_range("2024-01-01", periods=5, freq="D")
    equity = pd.Series([100.0, 120.0, 90.0, 95.0, 130.0], index=idx)
    # peak 120 -> trough 90 => -25%
    assert abs(max_drawdown(equity) - (-0.25)) < 1e-9


def test_win_rate_and_pl_ratio():
    trades = pd.DataFrame(
        [
            {"datetime": "2024-01-01", "symbol": "X", "side": "buy", "price": 10, "volume": 100, "commission": 0},
            {"datetime": "2024-01-02", "symbol": "X", "side": "sell", "price": 12, "volume": 100, "commission": 0},
            {"datetime": "2024-01-03", "symbol": "X", "side": "buy", "price": 12, "volume": 100, "commission": 0},
            {"datetime": "2024-01-04", "symbol": "X", "side": "sell", "price": 10, "volume": 100, "commission": 0},
        ]
    )
    # trade 1: +200 profit, trade 2: -200 loss => 50% win rate, 1:1 pl ratio
    assert win_rate(trades) == 0.5
    assert abs(profit_loss_ratio(trades) - 1.0) < 1e-9


def test_win_rate_empty_trades():
    assert win_rate(pd.DataFrame()) == 0.0
