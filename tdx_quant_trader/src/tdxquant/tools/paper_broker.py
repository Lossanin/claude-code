"""Paper ("准实盘") broker: real-time TDX quotes, simulated fills.

This is the practical way to run a strategy "live" without needing a
broker-specific order-routing integration: prices come from the real
market via `MarketDataClient`, but buy/sell orders are filled
instantly against those prices in-process (no real capital moves).

State (cash + positions) is derived from the trade log and equity-curve
tables in `Storage`, so stopping and restarting the process resumes
where it left off instead of losing history.
"""
import logging
import time

from tdxquant import config
from tdxquant.memory.storage import Storage
from tdxquant.schemas import Quote, Trade
from tdxquant.tools.broker_base import BrokerBase
from tdxquant.tools.market_data import MarketDataClient

logger = logging.getLogger(__name__)


class PaperBroker(BrokerBase):
    def __init__(
        self,
        strategy_name,
        initial_cash=1_000_000.0,
        storage: Storage = None,
        market_client: MarketDataClient = None,
        commission_rate=config.COMMISSION_RATE,
        min_commission=config.MIN_COMMISSION,
        stamp_tax_rate=config.STAMP_TAX_RATE,
    ):
        self.strategy_name = strategy_name
        self.storage = storage or Storage()
        self.market_client = market_client
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_tax_rate = stamp_tax_rate

        self.positions = self._restore_positions()
        self.cash = self._restore_cash(initial_cash)
        self._last_price = {}

    # -- state restore -----------------------------------------------------
    def _restore_positions(self):
        trades = self.storage.load_trades(self.strategy_name)
        positions = {}
        for _, t in trades.iterrows():
            sign = 1 if t["side"] == "buy" else -1
            positions[t["symbol"]] = positions.get(t["symbol"], 0) + sign * int(t["volume"])
        return positions

    def _restore_cash(self, initial_cash):
        curve = self.storage.load_equity_curve(self.strategy_name)
        if not curve.empty:
            return float(curve["cash"].iloc[-1])
        return initial_cash

    # -- broker interface ---------------------------------------------------
    def buy(self, symbol, price, volume):
        if volume <= 0:
            return None
        cost = price * volume
        commission = max(cost * self.commission_rate, self.min_commission)
        total = cost + commission
        if total > self.cash + 1e-6:
            logger.warning("BUY rejected: need %.2f, have %.2f", total, self.cash)
            return None
        self.cash -= total
        self.positions[symbol] = self.positions.get(symbol, 0) + volume
        return self._record(symbol, "buy", price, volume, commission)

    def sell(self, symbol, price, volume):
        if volume <= 0:
            return None
        held = self.positions.get(symbol, 0)
        if volume > held:
            logger.warning("SELL rejected: have %d, tried %d of %s", held, volume, symbol)
            return None
        proceeds = price * volume
        commission = max(proceeds * self.commission_rate, self.min_commission)
        stamp_tax = proceeds * self.stamp_tax_rate
        self.cash += proceeds - commission - stamp_tax
        self.positions[symbol] = held - volume
        return self._record(symbol, "sell", price, volume, commission + stamp_tax)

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

    def _record(self, symbol, side, price, volume, commission):
        import datetime as _dt

        now = _dt.datetime.now()
        trade = Trade(datetime=now, symbol=symbol, side=side, price=price, volume=volume, commission=commission)
        self.storage.save_trade(
            self.strategy_name, trade.symbol, trade.side, trade.price, trade.volume, trade.datetime, trade.commission
        )
        return trade.model_dump()

    # -- live loop ------------------------------------------------------
    def run(self, strategy_cls, symbols, params=None, interval=5, iterations=None, stop_event=None):
        """Poll real-time quotes every `interval` seconds and feed the
        strategy. Runs until `iterations` polls have happened or
        `stop_event` is set."""
        import datetime as _dt

        client = self.market_client or MarketDataClient()
        strategy = strategy_cls(broker=self, symbols=symbols, params=params)
        owns_connection = self.market_client is None
        if owns_connection:
            client.connect()

        try:
            count = 0
            while stop_event is None or not stop_event.is_set():
                quotes = client.get_quotes(symbols)
                if quotes.empty:
                    time.sleep(interval)
                    continue

                bars = {}
                for _, row in quotes.iterrows():
                    try:
                        quote = Quote.from_row(row)
                    except Exception:  # noqa: BLE001 - skip malformed rows
                        logger.warning("Skipping malformed quote row: %s", row.to_dict())
                        continue
                    if not quote.is_tradeable():
                        continue
                    bars[quote.symbol] = quote.to_bar().to_dict()
                    self._last_price[quote.symbol] = quote.price

                now = _dt.datetime.now()
                if bars:
                    strategy.on_bar(now, bars)
                    self.storage.save_equity_point(
                        self.strategy_name, now, self.cash,
                        self.get_equity(self._last_price) - self.cash,
                        self.get_equity(self._last_price),
                    )

                count += 1
                if iterations is not None and count >= iterations:
                    break
                time.sleep(interval)
        finally:
            strategy.on_finish()
            if owns_connection:
                client.disconnect()
