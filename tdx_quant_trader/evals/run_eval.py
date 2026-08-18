#!/usr/bin/env python3
"""Run a strategy eval: backtest it over historical (or synthetic) data
and score the result against pass/fail thresholds.

Examples:
    # against a synthetic, network-free dataset
    python evals/run_eval.py --strategy ma_cross --synthetic

    # against real data already fetched via scripts/fetch_history.py
    python evals/run_eval.py 600519 --strategy ma_cross --freq D
"""
import argparse
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _REPO_ROOT)
sys.path.insert(0, os.path.join(_REPO_ROOT, "src"))

from evals.datasets.synthetic import make_trend_reversal_series
from evals.scorers.strategy_scorer import Thresholds, score_backtest
from tdxquant.agents.executor import BacktestEngine
from tdxquant.agents.planner import STRATEGY_NAMES, load_strategy
from tdxquant.memory.storage import Storage
from tdxquant.observability.report import plot_equity_curve, print_metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("symbols", nargs="*", help="stored symbols to eval against (omit with --synthetic)")
    parser.add_argument("--strategy", default="ma_cross", choices=STRATEGY_NAMES)
    parser.add_argument("--freq", default="D")
    parser.add_argument("--cash", type=float, default=1_000_000.0)
    parser.add_argument("--fast", type=int, default=5)
    parser.add_argument("--slow", type=int, default=20)
    parser.add_argument("--lot", type=int, default=1000)
    parser.add_argument("--synthetic", action="store_true", help="run against the bundled synthetic dataset")
    parser.add_argument("--min-sharpe", type=float, default=0.0)
    parser.add_argument("--max-drawdown-floor", type=float, default=-0.40)
    parser.add_argument("--out", default="data/eval_equity_curve.png")
    args = parser.parse_args()

    if args.synthetic or not args.symbols:
        symbol = "SYNTH"
        data = {symbol: make_trend_reversal_series(symbol=symbol)}
        symbols = [symbol]
    else:
        storage = Storage()
        data = {}
        for symbol in args.symbols:
            df = storage.load_kline(symbol, args.freq)
            if df.empty:
                print(f"No stored data for {symbol}/{args.freq}; run scripts/fetch_history.py first, "
                      f"or pass --synthetic.")
                return 1
            data[symbol] = df
        symbols = args.symbols

    strategy_cls = load_strategy(args.strategy)
    engine = BacktestEngine(data, initial_cash=args.cash)
    results = engine.run(
        strategy_cls, symbols=symbols,
        params={"fast": args.fast, "slow": args.slow, "lot": args.lot},
    )

    print_metrics(results["equity_curve"], results["trades"])

    thresholds = Thresholds(min_sharpe=args.min_sharpe, max_drawdown_floor=args.max_drawdown_floor)
    score = score_backtest(results["equity_curve"], results["trades"], thresholds)
    print()
    print(score.summary())

    if not results["equity_curve"].empty:
        path = plot_equity_curve(results["equity_curve"], args.out)
        print(f"\nEquity curve chart saved to {path}")

    return 0 if score.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
