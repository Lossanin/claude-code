import pandas as pd

from tdxquant.memory.storage import Storage


def test_save_and_load_kline(tmp_path):
    storage = Storage(db_path=str(tmp_path / "test.sqlite3"))
    idx = pd.date_range("2024-01-01", periods=3, freq="D")
    df = pd.DataFrame(
        {"open": [10, 11, 12], "high": [10.5, 11.5, 12.5], "low": [9.5, 10.5, 11.5],
         "close": [10.2, 11.2, 12.2], "vol": [100, 200, 300], "amount": [1000, 2000, 3000]},
        index=idx,
    )
    n = storage.save_kline(df, "600519", "D")
    assert n == 3

    loaded = storage.load_kline("600519", "D")
    assert len(loaded) == 3
    assert loaded["close"].iloc[0] == 10.2


def test_save_kline_upsert_overwrites(tmp_path):
    storage = Storage(db_path=str(tmp_path / "test.sqlite3"))
    idx = pd.date_range("2024-01-01", periods=1, freq="D")
    df1 = pd.DataFrame({"open": [10], "high": [10], "low": [10], "close": [10], "vol": [1], "amount": [1]}, index=idx)
    df2 = pd.DataFrame({"open": [99], "high": [99], "low": [99], "close": [99], "vol": [9], "amount": [9]}, index=idx)

    storage.save_kline(df1, "600519", "D")
    storage.save_kline(df2, "600519", "D")

    loaded = storage.load_kline("600519", "D")
    assert len(loaded) == 1
    assert loaded["close"].iloc[0] == 99


def test_save_and_load_trades(tmp_path):
    storage = Storage(db_path=str(tmp_path / "test.sqlite3"))
    storage.save_trade("ma_cross", "600519", "buy", 10.0, 100, "2024-01-01 09:30:00", commission=5.0)
    storage.save_trade("ma_cross", "600519", "sell", 11.0, 100, "2024-01-02 09:30:00", commission=5.5)

    trades = storage.load_trades("ma_cross")
    assert len(trades) == 2
    assert trades.iloc[0]["side"] == "buy"
    assert trades.iloc[1]["side"] == "sell"

    other = storage.load_trades("other_strategy")
    assert other.empty


def test_save_and_load_equity_curve(tmp_path):
    storage = Storage(db_path=str(tmp_path / "test.sqlite3"))
    storage.save_equity_point("ma_cross", "2024-01-01 09:30:00", 100000, 0, 100000)
    storage.save_equity_point("ma_cross", "2024-01-02 09:30:00", 90000, 12000, 102000)

    curve = storage.load_equity_curve("ma_cross")
    assert len(curve) == 2
    assert curve["equity"].iloc[-1] == 102000
