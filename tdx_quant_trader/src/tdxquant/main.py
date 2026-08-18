"""Unified CLI entry point.

    tdxquant fetch 600519 000001.SZ --freq D --total 2000
    tdxquant backtest 600519 --strategy ma_cross
    tdxquant paper 600519 --strategy ma_cross --interval 5
    tdxquant live 600519 --strategy ma_cross --config path/to/client.json \
        --i-understand-this-uses-real-money

For formal, scored strategy evaluation (pass/fail against thresholds,
suitable for CI), use `evals/run_eval.py` instead — this CLI's `backtest`
subcommand is for quick, informal runs.
"""
import argparse
import sys

from tdxquant.agents.executor import BacktestEngine
from tdxquant.agents.planner import STRATEGY_NAMES, load_strategy
from tdxquant.memory.storage import Storage
from tdxquant.observability.logging import configure_logging
from tdxquant.observability.report import plot_equity_curve, print_metrics
from tdxquant.tools.market_data import MarketDataClient
from tdxquant.tools.paper_broker import PaperBroker


def _strategy_params(args):
    return {"fast": args.fast, "slow": args.slow, "lot": args.lot}


def cmd_fetch(args):
    storage = Storage()
    with MarketDataClient() as client:
        for symbol in args.symbols:
            print(f"Fetching {symbol} [{args.freq}] x{args.total} ...")
            df = client.get_kline_history(symbol, freq=args.freq, total=args.total)
            n = storage.save_kline(df, symbol, args.freq)
            print(f"  -> saved {n} bars ({df.index.min()} .. {df.index.max()})" if n else "  -> no data")
    return 0


def cmd_backtest(args):
    storage = Storage()
    data = {}
    for symbol in args.symbols:
        df = storage.load_kline(symbol, args.freq)
        if df.empty:
            print(f"No stored data for {symbol}/{args.freq}; run `tdxquant fetch` first.")
            return 1
        data[symbol] = df

    strategy_cls = load_strategy(args.strategy)
    engine = BacktestEngine(data, initial_cash=args.cash)
    results = engine.run(strategy_cls, symbols=args.symbols, params=_strategy_params(args))

    print_metrics(results["equity_curve"], results["trades"])
    path = plot_equity_curve(results["equity_curve"], args.out)
    print(f"Equity curve chart saved to {path}")
    return 0


def cmd_paper(args):
    strategy_cls = load_strategy(args.strategy)
    broker = PaperBroker(strategy_name=f"paper_{args.strategy}", initial_cash=args.cash)

    print(f"Starting paper trading with {args.strategy} on {args.symbols} "
          f"(poll every {args.interval}s, Ctrl+C to stop)")
    try:
        broker.run(
            strategy_cls, symbols=args.symbols, params=_strategy_params(args),
            interval=args.interval, iterations=args.iterations,
        )
    except KeyboardInterrupt:
        print("\nStopped.")

    trades = broker.storage.load_trades(broker.strategy_name)
    equity_curve = broker.storage.load_equity_curve(broker.strategy_name)
    if not equity_curve.empty:
        print_metrics(equity_curve, trades)
    else:
        print("No equity curve recorded yet (not enough polls happened).")
    return 0


def cmd_live(args):
    import time

    from tdxquant.tools.tdx_live_broker import TdxLiveBroker

    strategy_cls = load_strategy(args.strategy)
    broker = TdxLiveBroker(easytrader_client_type=args.client_type, config_path=args.config)
    strategy = strategy_cls(broker=broker, symbols=args.symbols, params=_strategy_params(args))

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
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="tdxquant", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="fetch and store historical K-line data")
    p_fetch.add_argument("symbols", nargs="+")
    p_fetch.add_argument("--freq", default="D", choices=["1min", "5min", "15min", "30min", "60min", "D", "W", "M"])
    p_fetch.add_argument("--total", type=int, default=1000)
    p_fetch.set_defaults(func=cmd_fetch)

    def add_strategy_args(p):
        p.add_argument("symbols", nargs="+")
        p.add_argument("--strategy", default="ma_cross", choices=STRATEGY_NAMES)
        p.add_argument("--cash", type=float, default=1_000_000.0)
        p.add_argument("--fast", type=int, default=5)
        p.add_argument("--slow", type=int, default=20)
        p.add_argument("--lot", type=int, default=1000)

    p_backtest = sub.add_parser("backtest", help="quick informal backtest against stored data")
    add_strategy_args(p_backtest)
    p_backtest.add_argument("--freq", default="D")
    p_backtest.add_argument("--out", default="data/equity_curve.png")
    p_backtest.set_defaults(func=cmd_backtest)

    p_paper = sub.add_parser("paper", help="paper trade against real-time quotes (simulated fills)")
    add_strategy_args(p_paper)
    p_paper.add_argument("--interval", type=float, default=5.0)
    p_paper.add_argument("--iterations", type=int, default=None)
    p_paper.set_defaults(func=cmd_paper)

    p_live = sub.add_parser("live", help="REAL order execution via easytrader — uses real money")
    add_strategy_args(p_live)
    p_live.add_argument("--client-type", default="universal_client")
    p_live.add_argument("--config", required=True)
    p_live.add_argument("--interval", type=float, default=5.0)
    p_live.add_argument(
        "--i-understand-this-uses-real-money", action="store_true", required=True,
        help="Required acknowledgement flag; this places real orders.",
    )
    p_live.set_defaults(func=cmd_live)

    return parser


def main(argv=None):
    configure_logging()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
