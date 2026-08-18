import datetime as dt

import pandas as pd
import pytest
from pydantic import ValidationError

from tdxquant.schemas import Bar, EquityPoint, Quote, Trade


def test_bar_round_trip():
    bar = Bar(open=10.0, high=10.5, low=9.5, close=10.2, vol=100)
    d = bar.to_dict()
    assert d["close"] == 10.2
    assert d["amount"] == 0.0


def test_trade_rejects_invalid_side():
    with pytest.raises(ValidationError):
        Trade(datetime=dt.datetime.now(), symbol="600519", side="hold", price=10.0, volume=100)


def test_trade_accepts_valid_side():
    trade = Trade(datetime=dt.datetime.now(), symbol="600519", side="buy", price=10.0, volume=100)
    assert trade.side == "buy"
    assert trade.commission == 0.0


def test_equity_point():
    point = EquityPoint(datetime=dt.datetime.now(), cash=1000.0, position_value=500.0, equity=1500.0)
    assert point.equity == 1500.0


def test_quote_from_row_and_tradeable():
    row = pd.Series({"symbol": "600519", "price": 10.5, "open": 10.0, "high": 10.8, "low": 9.9, "vol": 12345})
    quote = Quote.from_row(row)
    assert quote.is_tradeable()
    bar = quote.to_bar()
    assert bar.close == 10.5


def test_quote_zero_price_not_tradeable():
    row = pd.Series({"symbol": "600519", "price": 0, "last_close": 0})
    quote = Quote.from_row(row)
    assert not quote.is_tradeable()
