"""Local SQLite storage for K-line history, trades and equity curves.

Keeping this on plain sqlite3 (rather than an ORM) keeps the dependency
footprint small and the schema easy to inspect with any SQLite browser.
This is the toolkit's persistence layer — the "memory" a strategy or
paper/live broker resumes from across restarts.
"""
import sqlite3
from contextlib import closing

import pandas as pd

from tdxquant import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS kline (
    symbol   TEXT NOT NULL,
    freq     TEXT NOT NULL,
    datetime TEXT NOT NULL,
    open     REAL NOT NULL,
    high     REAL NOT NULL,
    low      REAL NOT NULL,
    close    REAL NOT NULL,
    vol      REAL,
    amount   REAL,
    PRIMARY KEY (symbol, freq, datetime)
);

CREATE TABLE IF NOT EXISTS trades (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy  TEXT NOT NULL,
    symbol    TEXT NOT NULL,
    side      TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    price     REAL NOT NULL,
    volume    INTEGER NOT NULL,
    commission REAL NOT NULL DEFAULT 0,
    datetime  TEXT NOT NULL,
    order_id  TEXT
);

CREATE TABLE IF NOT EXISTS equity_curve (
    strategy TEXT NOT NULL,
    datetime TEXT NOT NULL,
    cash     REAL NOT NULL,
    position_value REAL NOT NULL,
    equity   REAL NOT NULL,
    PRIMARY KEY (strategy, datetime)
);
"""


class Storage:
    def __init__(self, db_path=None):
        config.ensure_data_dir()
        self.db_path = db_path or config.DB_PATH
        with closing(self._connect()) as conn:
            conn.executescript(_SCHEMA)
            conn.commit()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    # ------------------------------------------------------------------
    # K-line
    # ------------------------------------------------------------------
    def save_kline(self, df: pd.DataFrame, symbol: str, freq: str):
        """Upsert a DataFrame indexed by datetime with OHLCV columns."""
        if df.empty:
            return 0
        records = df.reset_index().rename(columns={df.index.name or "index": "datetime"})
        records["symbol"] = symbol
        records["freq"] = freq
        records["datetime"] = records["datetime"].astype(str)
        cols = ["symbol", "freq", "datetime", "open", "high", "low", "close", "vol", "amount"]
        rows = records[cols].values.tolist()
        with closing(self._connect()) as conn:
            conn.executemany(
                """INSERT INTO kline (symbol, freq, datetime, open, high, low, close, vol, amount)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(symbol, freq, datetime) DO UPDATE SET
                       open=excluded.open, high=excluded.high, low=excluded.low,
                       close=excluded.close, vol=excluded.vol, amount=excluded.amount""",
                rows,
            )
            conn.commit()
        return len(rows)

    def load_kline(self, symbol: str, freq: str, start=None, end=None) -> pd.DataFrame:
        query = "SELECT datetime, open, high, low, close, vol, amount FROM kline WHERE symbol=? AND freq=?"
        params = [symbol, freq]
        if start:
            query += " AND datetime >= ?"
            params.append(str(start))
        if end:
            query += " AND datetime <= ?"
            params.append(str(end))
        query += " ORDER BY datetime ASC"
        with closing(self._connect()) as conn:
            df = pd.read_sql_query(query, conn, params=params, parse_dates=["datetime"])
        return df.set_index("datetime")

    # ------------------------------------------------------------------
    # Trades
    # ------------------------------------------------------------------
    def save_trade(self, strategy, symbol, side, price, volume, datetime, commission=0.0, order_id=None):
        with closing(self._connect()) as conn:
            conn.execute(
                """INSERT INTO trades (strategy, symbol, side, price, volume, commission, datetime, order_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (strategy, symbol, side, price, volume, commission, str(datetime), order_id),
            )
            conn.commit()

    def load_trades(self, strategy=None) -> pd.DataFrame:
        query = "SELECT * FROM trades"
        params = []
        if strategy:
            query += " WHERE strategy=?"
            params.append(strategy)
        query += " ORDER BY datetime ASC"
        with closing(self._connect()) as conn:
            return pd.read_sql_query(query, conn, params=params, parse_dates=["datetime"])

    # ------------------------------------------------------------------
    # Equity curve
    # ------------------------------------------------------------------
    def save_equity_point(self, strategy, datetime, cash, position_value, equity):
        with closing(self._connect()) as conn:
            conn.execute(
                """INSERT INTO equity_curve (strategy, datetime, cash, position_value, equity)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(strategy, datetime) DO UPDATE SET
                       cash=excluded.cash, position_value=excluded.position_value, equity=excluded.equity""",
                (strategy, str(datetime), cash, position_value, equity),
            )
            conn.commit()

    def save_equity_curve(self, df: pd.DataFrame, strategy: str):
        for dt, row in df.iterrows():
            self.save_equity_point(strategy, dt, row["cash"], row["position_value"], row["equity"])

    def load_equity_curve(self, strategy: str) -> pd.DataFrame:
        query = "SELECT datetime, cash, position_value, equity FROM equity_curve WHERE strategy=? ORDER BY datetime ASC"
        with closing(self._connect()) as conn:
            df = pd.read_sql_query(query, conn, params=[strategy], parse_dates=["datetime"])
        return df.set_index("datetime")
