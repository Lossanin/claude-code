"""Turn backtest/paper-trading results into a readable report + charts."""
import os

import matplotlib

matplotlib.use("Agg")  # headless-safe; no display required
import matplotlib.pyplot as plt

from tdxquant.observability.metrics import calc_metrics


def print_metrics(equity_curve, trades):
    m = calc_metrics(equity_curve, trades)
    print("=" * 40)
    print("Performance summary")
    print("=" * 40)
    print(f"Total return       : {m['total_return']:.2%}")
    print(f"Annualized return  : {m['annualized_return']:.2%}")
    print(f"Max drawdown       : {m['max_drawdown']:.2%}")
    print(f"Sharpe ratio       : {m['sharpe_ratio']:.2f}")
    print(f"Win rate           : {m['win_rate']:.2%}")
    print(f"Profit/loss ratio  : {m['profit_loss_ratio']:.2f}")
    print(f"Number of trades   : {m['num_trades']}")
    return m


def plot_equity_curve(equity_curve, out_path):
    if equity_curve.empty:
        raise ValueError("equity_curve is empty; nothing to plot")

    equity = equity_curve["equity"]
    running_max = equity.cummax()
    drawdown = equity / running_max - 1.0

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]}
    )
    ax1.plot(equity.index, equity.values, color="#1f77b4", label="Equity")
    ax1.set_ylabel("Equity")
    ax1.legend(loc="upper left")
    ax1.grid(alpha=0.3)

    ax2.fill_between(drawdown.index, drawdown.values * 100, 0, color="#d62728", alpha=0.4)
    ax2.set_ylabel("Drawdown (%)")
    ax2.grid(alpha=0.3)

    fig.autofmt_xdate()
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
