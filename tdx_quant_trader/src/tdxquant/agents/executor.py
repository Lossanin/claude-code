"""Event-driven backtest engine — the "executor" that carries out a
planner's (Strategy's) buy/sell decisions against historical data.

The engine itself implements the broker interface (buy/sell/get_position/
get_cash/get_equity) that `tdxquant.agents.planner.Strategy` expects, so a
strategy written for backtesting runs unmodified against
`tdxquant.tools.paper_broker.PaperBroker` or `TdxLiveBroker` later — those
two fulfill the same "executor" role for live contexts, but live in
tools/ because they wrap external I/O (network calls to TDX / a broker
client) rather than a purely in-memory historical replay.

Fill model: orders fill immediately at the price the strategy requests
(typically the current bar's close) — i.e. no slippage/partial fills are
simulated. This is the standard simplification for a first-pass backtest;
tighten it (e.g. fill at next bar's open) if you need more realism.
"""
import datetime as dt
import logging

import pandas as pd

from tdxquant import config
from tdxquant.schemas import Bar, EquityPoint, Trade

logger = logging.getLogger(__name__)


class BacktestEngine:
    def __init__(
        self,
        data,
        initial_cash=1_000_000.0,
        commission_rate=config.COMMISSION_RATE,
        min_commission=config.MIN_COMMISSION,
        stamp_tax_rate=config.STAMP_TAX_RATE,
    ):
        """`data`: dict of {symbol: DataFrame(open,high,low,close,vol,...)}
        indexed by datetime, ascending."""
        if not data:
            raise ValueError("data must contain at least one symbol")
        self.data = data
        self.initial_cash = initial_cash
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_tax_rate = stamp_tax_rate

        self.cash = initial_cash
        self.positions = {s: 0 for s in data}
        self._last_price = {s: None for s in data}
        self.trades = []
        self._equity_curve = []
        self._current_dt = None

    # -- broker interface -------------------------------------------------
    def buy(self, symbol, price, volume):
        if volume <= 0:
            return None
        cost = price * volume
        commission = max(cost * self.commission_rate, self.min_commission)
        total = cost + commission
        if total > self.cash + 1e-6:
            logger.warning(
                "[%s] BUY rejected: need %.2f cash, have %.2f (%s x%d @ %.3f)",
                self._current_dt, total, self.cash, symbol, volume, price,
            )
            return None
        self.cash -= total
        self.positions[symbol] = self.positions.get(symbol, 0) + volume
        return self._record_trade(symbol, "buy", price, volume, commission)

    def sell(self, symbol, price, volume):
        if volume <= 0:
            return None
        held = self.positions.get(symbol, 0)
        if volume > held:
            logger.warning(
                "[%s] SELL rejected: have %d, tried to sell %d of %s",
                self._current_dt, held, volume, symbol,
            )
            return None
        proceeds = price * volume
        commission = max(proceeds * self.commission_rate, self.min_commission)
        stamp_tax = proceeds * self.stamp_tax_rate
        net = proceeds - commission - stamp_tax
        self.cash += net
        self.positions[symbol] = held - volume
        return self._record_trade(symbol, "sell", price, volume, commission + stamp_tax)

    def get_position(self, symbol) -> int:
        return self.positions.get(symbol, 0)

    def get_cash(self) -> float:
        return self.cash

    def get_equity(self, prices=None) -> float:
        prices = prices or self._last_price
        position_value = sum(
            (self.positions.get(s, 0) or 0) * (prices.get(s) or 0) for s in self.positions
        )
        return self.cash + position_value

    # -- internal ----------------------------------------------------------
    def _record_trade(self, symbol, side, price, volume, commission):
        trade = Trade(
            datetime=self._current_dt or dt.datetime.now(), symbol=symbol, side=side,
            price=price, volume=volume, commission=commission,
        )
        trade_dict = trade.model_dump()
        self.trades.append(trade_dict)
        return trade_dict

    # -- run -----------------------------------------------------------
    def run(self, strategy_cls, symbols=None, params=None):
        symbols = list(symbols or self.data.keys())
        strategy = strategy_cls(broker=self, symbols=symbols, params=params)

        timeline = sorted(set().union(*(df.index for df in self.data.values())))
        for dt in timeline:
            self._current_dt = dt
            bars = {}
            for s in symbols:
                df = self.data.get(s)
                if df is None or dt not in df.index:
                    continue
                row = df.loc[dt]
                bar = Bar(
                    open=float(row["open"]), high=float(row["high"]),
                    low=float(row["low"]), close=float(row["close"]),
                    vol=float(row.get("vol", 0)),
                )
                bars[s] = bar.to_dict()
                self._last_price[s] = bar.close

            if bars:
                strategy.on_bar(dt, bars)

            position_value = sum(
                (self.positions.get(s, 0) or 0) * (self._last_price.get(s) or 0)
                for s in symbols
            )
            point = EquityPoint(
                datetime=dt, cash=self.cash, position_value=position_value,
                equity=self.cash + position_value,
            )
            self._equity_curve.append(point.model_dump())

        strategy.on_finish()
        return self.results()

    def results(self):
        equity_df = pd.DataFrame(self._equity_curve).set_index("datetime") if self._equity_curve else pd.DataFrame(
            columns=["cash", "position_value", "equity"]
        )
        trades_df = pd.DataFrame(self.trades)
        return {"equity_curve": equity_df, "trades": trades_df}
