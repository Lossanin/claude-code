#!/usr/bin/env python3
"""Run a strategy against real-time TDX quotes with REAL order execution.

Requires the optional `easytrader` dependency, Windows, and your broker's
TDX-based trading client installed & logged in — see
tdxquant/trading/tdx_live_broker.py for the full explanation of why this
can't be a zero-setup, cross-broker, cross-platform thing.

*** THIS SENDS REAL ORDERS WITH REAL MONEY. Test with run_paper_trade.py
*** first, understand the strategy, and start with a tiny position size.

Example:
    python scripts/run_live_trade.py 600519 --strategy ma_cross \
        --client-type universal_client --config path/to/client_config.json
"""
import argparse
import importlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tdxquant.data.market_data import MarketDataClient
from tdxquant.trading.tdx_live_broker import TdxLiveBroker

STRATEGIES = {
    "ma_cross": ("tdxquant.strategy.examples.ma_cross", "MACrossStrategy"),
    "rsi_reversion": ("tdxquant.strategy.examples.rsi_reversion", "RSIReversionStrategy"),
}


def load_strategy(name):
    module_path, class_name = STRATEGIES[name]
    module = importlib.import_module(module_path)
    return getattr(module, class_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--strategy", default="ma_cross", choices=list(STRATEGIES))
    parser.add_argument("--client-type", default="universal_client")
    parser.add_argument("--config", required=True, help="easytrader client config path")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--fast", type=int, default=5)
    parser.add_argument("--slow", type=int, default=20)
    parser.add_argument("--lot", type=int, default=1000)
    parser.add_argument(
        "--i-understand-this-uses-real-money", action="store_true", required=True,
        help="Required acknowledgement flag; this script places real orders.",
    )
    args = parser.parse_args()

    strategy_cls = load_strategy(args.strategy)
    broker = TdxLiveBroker(easytrader_client_type=args.client_type, config_path=args.config)
    strategy = strategy_cls(
        broker=broker, symbols=args.symbols,
        params={"fast": args.fast, "slow": args.slow, "lot": args.lot},
    )

    print(f"LIVE trading started for {args.symbols}. Ctrl+C to stop.")
    with MarketDataClient() as client:
        try:
            while True:
                quotes = client.get_quotes(args.symbols)
                bars = {}
                for _, row in quotes.iterrows():
                    close = float(row.get("price") or row.get("last_close") or 0)
                    if close <= 0:
                        continue
                    bars[row["symbol"]] = {
                        "open": float(row.get("open", close)),
                        "high": float(row.get("high", close)),
                        "low": float(row.get("low", close)),
                        "close": close,
                        "vol": float(row.get("vol", 0)),
                    }
                if bars:
                    strategy.on_bar(time.time(), bars)
                time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\nStopped.")
        finally:
            strategy.on_finish()


if __name__ == "__main__":
    main()
