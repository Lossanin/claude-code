"""Dual moving-average crossover, the "hello world" of trend strategies.

Buys the fast MA crossing above the slow MA, sells (flattens) on the
opposite cross. Position size is a fixed number of shares from params,
rounded down to a lot of 100 (China A-share board lot).
"""
from collections import deque

from tdxquant.agents.planner import Strategy


class MACrossStrategy(Strategy):
    name = "ma_cross"

    def on_init(self):
        self.fast = self.params.get("fast", 5)
        self.slow = self.params.get("slow", 20)
        self.lot = self.params.get("lot", 1000)
        self._hist = {s: deque(maxlen=self.slow) for s in self.symbols}
        self._prev_signal = {s: 0 for s in self.symbols}

    def on_bar(self, dt, bars):
        for symbol in self.symbols:
            bar = bars.get(symbol)
            if bar is None:
                continue
            close = bar["close"]
            hist = self._hist[symbol]
            hist.append(close)
            if len(hist) < self.slow:
                continue

            fast_ma = sum(list(hist)[-self.fast :]) / self.fast
            slow_ma = sum(hist) / self.slow
            signal = 1 if fast_ma > slow_ma else -1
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
