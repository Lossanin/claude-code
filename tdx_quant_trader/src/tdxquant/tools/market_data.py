"""Market-data access via the Tongdaxin (TDX) quote protocol, through pytdx.

This is a "tool" in the agent sense: it's the side-effecting operation
(network I/O against a TDX server) that agents/planner.py and
agents/executor.py call to get the data they reason over.

pytdx.hq.TdxHq_API talks to a public TDX quote server over a raw TCP
protocol; this module wraps it with:
  - automatic server selection / failover across a list of known hosts
  - K-line history fetching with pagination (a single pytdx request caps
    out at a few hundred bars)
  - batched real-time quote snapshots
  - conversion to tidy pandas DataFrames with a proper datetime index

Reference: https://help.tdx.com.cn/quant/
"""
import logging
import time
from contextlib import contextmanager

import pandas as pd

from pytdx.hq import TdxHq_API
from pytdx.params import TDXParams

from tdxquant import config
from tdxquant.utils.symbols import to_market_code

logger = logging.getLogger(__name__)

# freq string -> pytdx K-line category. getattr() with a fallback keeps
# this working even if a pytdx version renames/drops a constant.
_FREQ_TO_CATEGORY = {
    "1min": getattr(TDXParams, "KLINE_TYPE_1MIN", 8),
    "5min": getattr(TDXParams, "KLINE_TYPE_5MIN", 0),
    "15min": getattr(TDXParams, "KLINE_TYPE_15MIN", 1),
    "30min": getattr(TDXParams, "KLINE_TYPE_30MIN", 2),
    "60min": getattr(TDXParams, "KLINE_TYPE_1HOUR", 3),
    "D": getattr(TDXParams, "KLINE_TYPE_DAILY", 4),
    "W": getattr(TDXParams, "KLINE_TYPE_WEEKLY", 5),
    "M": getattr(TDXParams, "KLINE_TYPE_MONTHLY", 6),
}

# Real TDX quote requests are rejected past a handful of instruments;
# chunk requests to stay well under that.
_MAX_QUOTES_PER_REQUEST = 50


class MarketDataClient:
    """Thin, resilient wrapper around pytdx.hq.TdxHq_API."""

    def __init__(self, servers=None, timeout=config.CONNECT_TIMEOUT):
        self.servers = list(servers or config.DEFAULT_HQ_SERVERS)
        self.timeout = timeout
        self.api = TdxHq_API(heartbeat=True)
        self._connected_server = None

    def connect(self):
        """Connect to the first reachable server in self.servers."""
        last_exc = None
        for ip, port in self.servers:
            try:
                ok = self.api.connect(ip, port, time_out=self.timeout)
                if ok:
                    self._connected_server = (ip, port)
                    logger.info("Connected to TDX server %s:%s", ip, port)
                    return self
            except Exception as exc:  # noqa: BLE001 - failover to next host
                last_exc = exc
                logger.warning("Failed to connect to %s:%s (%s)", ip, port, exc)
        raise ConnectionError(
            f"Could not connect to any TDX server out of {self.servers}"
        ) from last_exc

    def disconnect(self):
        try:
            self.api.disconnect()
        except Exception:  # noqa: BLE001 - best-effort cleanup
            pass
        self._connected_server = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.disconnect()

    # ------------------------------------------------------------------
    # K-line history
    # ------------------------------------------------------------------
    def get_kline(self, symbol, freq="D", count=800, market=None):
        """Fetch up to `count` most recent bars (single request, <=800)."""
        if freq not in _FREQ_TO_CATEGORY:
            raise ValueError(f"Unsupported freq {freq!r}; choose from {list(_FREQ_TO_CATEGORY)}")
        count = min(count, config.MAX_BARS_PER_REQUEST)
        mkt, code = self._resolve(symbol, market)
        category = _FREQ_TO_CATEGORY[freq]
        raw = self.api.get_security_bars(category, mkt, code, 0, count)
        return self._bars_to_df(raw, freq)

    def get_kline_history(self, symbol, freq="D", total=3000, market=None):
        """Fetch up to `total` bars, paging backwards past the 800 cap."""
        if freq not in _FREQ_TO_CATEGORY:
            raise ValueError(f"Unsupported freq {freq!r}; choose from {list(_FREQ_TO_CATEGORY)}")
        mkt, code = self._resolve(symbol, market)
        category = _FREQ_TO_CATEGORY[freq]

        chunks = []
        start = 0
        while start < total:
            batch = min(config.MAX_BARS_PER_REQUEST, total - start)
            raw = self.api.get_security_bars(category, mkt, code, start, batch)
            if not raw:
                break
            chunks.append(raw)
            if len(raw) < batch:
                break  # ran out of history
            start += batch

        if not chunks:
            return self._bars_to_df([], freq)

        all_bars = [bar for chunk in reversed(chunks) for bar in chunk]
        df = self._bars_to_df(all_bars, freq)
        return df[~df.index.duplicated(keep="last")].sort_index()

    def _bars_to_df(self, raw_bars, freq):
        df = self.api.to_df(raw_bars)
        if df.empty:
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "vol", "amount"]
            )
        if freq in ("D", "W", "M"):
            dt = pd.to_datetime(
                df[["year", "month", "day"]].astype(str).agg("-".join, axis=1)
            )
        else:
            dt = pd.to_datetime(
                df[["year", "month", "day", "hour", "minute"]]
                .astype(str)
                .agg(lambda r: f"{r[0]}-{r[1]}-{r[2]} {r[3]}:{r[4]}", axis=1)
            )
        df = df.assign(datetime=dt).set_index("datetime").sort_index()
        keep = ["open", "high", "low", "close", "vol", "amount"]
        return df[keep]

    # ------------------------------------------------------------------
    # Real-time quotes
    # ------------------------------------------------------------------
    def get_quotes(self, symbols):
        """Return a DataFrame of the latest snapshot quote for each symbol.

        Row order matches `symbols` (TDX returns quotes in request order),
        and a `symbol` column is added alongside the raw `market`/`code`
        fields for convenience.
        """
        pairs = [self._resolve(s) for s in symbols]
        frames = []
        matched_symbols = []
        for i in range(0, len(pairs), _MAX_QUOTES_PER_REQUEST):
            chunk = pairs[i : i + _MAX_QUOTES_PER_REQUEST]
            raw = self.api.get_security_quotes(chunk)
            if raw:
                frames.append(self.api.to_df(raw))
                matched_symbols.extend(symbols[i : i + len(raw)])
        if not frames:
            return pd.DataFrame()
        df = pd.concat(frames, ignore_index=True)
        df["symbol"] = matched_symbols
        return df

    def poll_quotes(self, symbols, interval=3, on_quote=None, stop_event=None):
        """Generator/callback loop yielding fresh quote snapshots.

        Intended for paper/live trading loops where you need periodic
        real-time prices (TDX's protocol is poll-based, not push-based).
        Yields a DataFrame every `interval` seconds until `stop_event` is
        set (a threading.Event) or the caller stops iterating.
        """
        while stop_event is None or not stop_event.is_set():
            df = self.get_quotes(symbols)
            if on_quote is not None:
                on_quote(df)
            yield df
            time.sleep(interval)

    # ------------------------------------------------------------------
    def _resolve(self, symbol, market=None):
        if market is not None:
            from tdxquant.utils.symbols import normalize_code

            return market, normalize_code(symbol)
        return to_market_code(symbol)


@contextmanager
def client(servers=None, timeout=config.CONNECT_TIMEOUT):
    """Convenience context manager: `with client() as c: c.get_kline(...)`."""
    c = MarketDataClient(servers=servers, timeout=timeout)
    c.connect()
    try:
        yield c
    finally:
        c.disconnect()
