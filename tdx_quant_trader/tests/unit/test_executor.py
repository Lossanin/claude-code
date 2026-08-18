import pandas as pd
import pytest

from tdxquant.agents.executor import BacktestEngine
from tdxquant.agents.planner import Strategy


def make_df(prices):
    idx = pd.date_range("2024-01-01", periods=len(prices), freq="D")
    return pd.DataFrame(
        {"open": prices, "high": prices, "low": prices, "close": prices, "vol": [1000] * len(prices)},
        index=idx,
    )


class BuyOnceSellLastStrategy(Strategy):
    name = "buy_once_sell_last"

    def on_init(self):
        self.bought = False
        self._bar_count = 0
        self._total_bars = self.params["total_bars"]

    def on_bar(self, dt, bars):
        self._bar_count += 1
        bar = bars["X"]
        if not self.bought:
            self.buy("X", bar["close"], 100)
            self.bought = True
        elif self._bar_count == self._total_bars:
            pos = self.position("X")
            if pos:
                self.sell("X", bar["close"], pos)


def test_buy_and_sell_updates_cash_and_position():
    df = make_df([10.0, 11.0, 12.0])
    engine = BacktestEngine({"X": df}, initial_cash=100_000)

    trade = engine.buy("X", 10.0, 100)
    assert trade is not None
    assert engine.get_position("X") == 100
    assert engine.get_cash() < 100_000 - 1000  # cost + commission

    trade = engine.sell("X", 11.0, 100)
    assert trade is not None
    assert engine.get_position("X") == 0
    # sold higher than bought, minus fees, should net a profit
    assert engine.get_cash() > 100_000


def test_buy_rejected_when_insufficient_cash():
    df = make_df([10.0])
    engine = BacktestEngine({"X": df}, initial_cash=500)
    trade = engine.buy("X", 10.0, 1000)  # costs 10,000 > 500 cash
    assert trade is None
    assert engine.get_position("X") == 0


def test_sell_rejected_when_no_position():
    df = make_df([10.0])
    engine = BacktestEngine({"X": df}, initial_cash=100_000)
    trade = engine.sell("X", 10.0, 100)
    assert trade is None


def test_run_produces_equity_curve_and_trades():
    prices = [10.0, 10.5, 11.0, 11.5, 12.0]
    df = make_df(prices)
    engine = BacktestEngine({"X": df}, initial_cash=100_000)

    results = engine.run(BuyOnceSellLastStrategy, symbols=["X"], params={"total_bars": len(prices)})
    equity_curve = results["equity_curve"]
    trades = results["trades"]

    assert len(equity_curve) == len(prices)
    assert len(trades) == 2  # one buy, one sell
    assert trades.iloc[0]["side"] == "buy"
    assert trades.iloc[1]["side"] == "sell"
    # ended flat, so equity == cash and should reflect the up-trend profit
    final_equity = equity_curve["equity"].iloc[-1]
    assert final_equity > 100_000
    assert equity_curve["position_value"].iloc[-1] == 0
