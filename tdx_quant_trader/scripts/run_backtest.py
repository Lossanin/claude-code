#!/usr/bin/env python3
"""Run a strategy backtest against locally stored K-line data.

Example:
    python scripts/fetch_history.py 600519 --freq D --total 1000
    python scripts/run_backtest.py 600519 --strategy ma_cross --freq D \
        --fast 5 --slow 20 --lot 1000 --cash 1000000
"""
import argparse
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tdxquant.analysis.report import plot_equity_curve, print_metrics
from tdxquant.backtest.engine import BacktestEngine
from tdxquant.data.storage import Storage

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
    parser.add_argument("--freq", default="D")
    parser.add_argument("--cash", type=float, default=1_000_000.0)
    parser.add_argument("--fast", type=int, default=5)
    parser.add_argument("--slow", type=int, default=20)
    parser.add_argument("--lot", type=int, default=1000)
    parser.add_argument("--out", default="var/equity_curve.png")
    args = parser.parse_args()

    storage = Storage()
    data = {}
    for symbol in args.symbols:
        df = storage.load_kline(symbol, args.freq)
        if df.empty:
            print(f"No stored data for {symbol}/{args.freq}; run fetch_history.py first.")
            return
        data[symbol] = df

    strategy_cls = load_strategy(args.strategy)
    engine = BacktestEngine(data, initial_cash=args.cash)
    results = engine.run(
        strategy_cls,
        symbols=args.symbols,
        params={"fast": args.fast, "slow": args.slow, "lot": args.lot},
    )

    print_metrics(results["equity_curve"], results["trades"])
    path = plot_equity_curve(results["equity_curve"], args.out)
    print(f"Equity curve chart saved to {path}")


if __name__ == "__main__":
    main()
