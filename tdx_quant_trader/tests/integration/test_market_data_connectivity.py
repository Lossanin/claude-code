"""Integration tests that need a real connection to a TDX quote server.

Skipped by default (see tests/conftest.py) — this sandbox/CI environment
has no outbound access to TDX's servers. Run explicitly with:
    pytest tests/integration --run-network
on a machine with normal internet access to verify connectivity end to end.
"""
from tdxquant.tools.market_data import MarketDataClient


def test_connect_and_fetch_daily_kline():
    with MarketDataClient() as client:
        df = client.get_kline("600519", freq="D", count=5)
    assert not df.empty
    assert {"open", "high", "low", "close"}.issubset(df.columns)


def test_get_quotes():
    with MarketDataClient() as client:
        df = client.get_quotes(["600519", "000001.SZ"])
    assert len(df) == 2
