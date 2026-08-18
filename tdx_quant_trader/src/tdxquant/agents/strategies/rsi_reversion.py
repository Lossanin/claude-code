"""RSI mean-reversion: buy oversold, sell overbought."""
from collections import deque

from tdxquant.agents.planner import Strategy


def _rsi(closes, period):
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, period + 1):
        change = closes[i] - closes[i - 1]
        gains.append(max(change, 0))
        losses.append(max(-change, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


class RSIReversionStrategy(Strategy):
    name = "rsi_reversion"

    def on_init(self):
        self.period = self.params.get("period", 14)
        self.oversold = self.params.get("oversold", 30)
        self.overbought = self.params.get("overbought", 70)
        self.lot = self.params.get("lot", 1000)
        self._hist = {s: deque(maxlen=self.period + 1) for s in self.symbols}

    def on_bar(self, dt, bars):
        for symbol in self.symbols:
            bar = bars.get(symbol)
            if bar is None:
                continue
            close = bar["close"]
            hist = self._hist[symbol]
            hist.append(close)

            rsi = _rsi(list(hist), self.period)
            if rsi is None:
                continue

            pos = self.position(symbol)
            if rsi < self.oversold and pos == 0:
                self.buy(symbol, close, self.lot)
            elif rsi > self.overbought and pos > 0:
                self.sell(symbol, close, pos)
