"""Strategy base class.

A Strategy is written once against this interface and can then run
unmodified under three different "brokers":
  - `tdxquant.backtest.engine.BacktestEngine` (historical simulation)
  - `tdxquant.trading.paper_broker.PaperBroker` (real-time quotes, simulated
    fills — i.e. "准实盘" paper trading)
  - `tdxquant.trading.tdx_live_broker.TdxLiveBroker` (real order routing)

All three brokers implement the same minimal interface:
    buy(symbol, price, volume) -> trade dict
    sell(symbol, price, volume) -> trade dict
    get_position(symbol) -> int
    get_cash() -> float
    get_equity(prices: dict) -> float
"""
from abc import ABC, abstractmethod


class Strategy(ABC):
    name = "strategy"

    def __init__(self, broker, symbols, params=None):
        self.broker = broker
        self.symbols = list(symbols)
        self.params = params or {}
        self.on_init()

    def on_init(self):
        """Called once before the first bar/tick. Override for setup."""

    @abstractmethod
    def on_bar(self, dt, bars):
        """Called once per bar/tick.

        dt: the current timestamp
        bars: dict of {symbol: {"open":..,"high":..,"low":..,"close":..,"vol":..}}
        """
        raise NotImplementedError

    def on_finish(self):
        """Called once after the last bar (backtest) or on shutdown (live)."""

    # -- convenience wrappers around the broker -------------------------
    def buy(self, symbol, price, volume):
        return self.broker.buy(symbol, price, volume)

    def sell(self, symbol, price, volume):
        return self.broker.sell(symbol, price, volume)

    def position(self, symbol) -> int:
        return self.broker.get_position(symbol)

    def cash(self) -> float:
        return self.broker.get_cash()

    def log(self, msg):
        print(f"[{self.name}] {msg}")
