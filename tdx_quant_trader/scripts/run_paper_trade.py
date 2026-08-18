#!/usr/bin/env python3
"""Run a strategy "live" against real-time TDX quotes with simulated fills
(paper / 准实盘 trading — no real orders are sent to any broker).

Example:
    python scripts/run_paper_trade.py 600519 000001.SZ \
        --strategy ma_cross --interval 5 --cash 1000000
Ctrl+C to stop.
"""
import argparse
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tdxquant.analysis.report import print_metrics
from tdxquant.trading.paper_broker import PaperBroker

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
    parser.add_argument("--cash", type=float, default=1_000_000.0)
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between quote polls")
    parser.add_argument("--iterations", type=int, default=None, help="stop after N polls (default: run forever)")
    parser.add_argument("--fast", type=int, default=5)
    parser.add_argument("--slow", type=int, default=20)
    parser.add_argument("--lot", type=int, default=1000)
    args = parser.parse_args()

    strategy_cls = load_strategy(args.strategy)
    broker = PaperBroker(strategy_name=f"paper_{args.strategy}", initial_cash=args.cash)

    print(f"Starting paper trading with {args.strategy} on {args.symbols} "
          f"(poll every {args.interval}s, Ctrl+C to stop)")
    try:
        broker.run(
            strategy_cls,
            symbols=args.symbols,
            params={"fast": args.fast, "slow": args.slow, "lot": args.lot},
            interval=args.interval,
            iterations=args.iterations,
        )
    except KeyboardInterrupt:
        print("\nStopped.")

    trades = broker.storage.load_trades(broker.strategy_name)
    equity_curve = broker.storage.load_equity_curve(broker.strategy_name)
    if not equity_curve.empty:
        print_metrics(equity_curve, trades)
    else:
        print("No equity curve recorded yet (not enough polls happened).")


if __name__ == "__main__":
    main()
