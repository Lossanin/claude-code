"""Strategy base class — the "planner" that decides what to trade.

A Strategy is written once against this interface and can then run
unmodified under three different execution backends ("executors" in the
agent sense, all living in tools/ or agents/executor.py):
  - `tdxquant.agents.executor.BacktestEngine` (historical simulation)
  - `tdxquant.tools.paper_broker.PaperBroker` (real-time quotes, simulated
    fills — i.e. "准实盘" paper trading)
  - `tdxquant.tools.tdx_live_broker.TdxLiveBroker` (real order routing)

All three brokers implement the same minimal interface:
    buy(symbol, price, volume) -> trade dict
    sell(symbol, price, volume) -> trade dict
    get_position(symbol) -> int
    get_cash() -> float
    get_equity(prices: dict) -> float

Concrete strategies (the actual "plans") live in agents/strategies/.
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


# Registry of bundled strategies, keyed by name, populated lazily to avoid
# importing every strategy module (and its deps) just to use one.
_STRATEGY_MODULES = {
    "ma_cross": ("tdxquant.agents.strategies.ma_cross", "MACrossStrategy"),
    "rsi_reversion": ("tdxquant.agents.strategies.rsi_reversion", "RSIReversionStrategy"),
    "rps": ("tdxquant.agents.strategies.rps_strategy", "RPSStrategy"),
}


def load_strategy(name: str):
    """Look up a bundled Strategy subclass by name (see STRATEGY_NAMES)."""
    import importlib

    if name not in _STRATEGY_MODULES:
        raise KeyError(f"Unknown strategy {name!r}; choose from {STRATEGY_NAMES}")
    module_path, class_name = _STRATEGY_MODULES[name]
    module = importlib.import_module(module_path)
    return getattr(module, class_name)


STRATEGY_NAMES = list(_STRATEGY_MODULES)
