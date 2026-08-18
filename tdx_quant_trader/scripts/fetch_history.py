#!/usr/bin/env python3
"""One-off data-prep script: fetch historical K-line data from TDX and
store it locally. (Equivalent to `tdxquant fetch`, kept here as a
standalone script per the scripts/ convention for data preparation.)

Example:
    python scripts/fetch_history.py 600519 000001.SZ --freq D --total 2000
"""
import argparse
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO_ROOT, "src"))

from tdxquant.memory.storage import Storage
from tdxquant.tools.market_data import MarketDataClient


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", nargs="+", help="e.g. 600519 000001.SZ")
    parser.add_argument("--freq", default="D", choices=["1min", "5min", "15min", "30min", "60min", "D", "W", "M"])
    parser.add_argument("--total", type=int, default=1000, help="number of bars to fetch")
    args = parser.parse_args()

    storage = Storage()
    with MarketDataClient() as client:
        for symbol in args.symbols:
            print(f"Fetching {symbol} [{args.freq}] x{args.total} ...")
            df = client.get_kline_history(symbol, freq=args.freq, total=args.total)
            n = storage.save_kline(df, symbol, args.freq)
            print(f"  -> saved {n} bars ({df.index.min()} .. {df.index.max()})" if n else "  -> no data")


if __name__ == "__main__":
    main()
