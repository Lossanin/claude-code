"""RPS (Relative Price Strength) momentum strategy.

Buy when price is strong relative to its moving average (RPS > buy_threshold),
sell when price weakens (RPS < sell_threshold). RPS = Current Price / SMA.
"""
from collections import deque

from tdxquant.agents.planner import Strategy


class RPSStrategy(Strategy):
    name = "rps"

    def on_init(self):
        self.period = self.params.get("period", 20)
        self.buy_threshold = self.params.get("buy_threshold", 1.05)
        self.sell_threshold = self.params.get("sell_threshold", 0.95)
        self.lot = self.params.get("lot", 1000)
        self._hist = {s: deque(maxlen=self.period) for s in self.symbols}
        self._prev_signal = {s: 0 for s in self.symbols}

    def on_bar(self, dt, bars):
        for symbol in self.symbols:
            bar = bars.get(symbol)
            if bar is None:
                continue
            close = bar["close"]
            hist = self._hist[symbol]
            hist.append(close)
            if len(hist) < self.period:
                continue

            sma = sum(hist) / self.period
            rps = close / sma
            signal = 1 if rps > self.buy_threshold else (-1 if rps < self.sell_threshold else 0)
            prev = self._prev_signal[symbol]

            if signal == 1 and prev != 1:
                pos = self.position(symbol)
                if pos == 0:
                    self.buy(symbol, close, self.lot)
            elif signal == -1 and prev != -1:
                pos = self.position(symbol)
                if pos > 0:
                    self.sell(symbol, close, pos)

            self._prev_signal[symbol] = signal
