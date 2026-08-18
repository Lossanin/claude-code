"""Performance metrics for an equity curve / trade log.

Lives in the installed package (rather than evals/) because it's used
both for post-hoc eval scoring (evals/scorers/) and for live reporting
after a paper/live trading run (observability/report.py) — the runtime
package needs it regardless of whether evals/ is even present.
"""
import numpy as np
import pandas as pd

TRADING_DAYS_PER_YEAR = 252


def total_return(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    return equity.iloc[-1] / equity.iloc[0] - 1.0


def annualized_return(equity: pd.Series) -> float:
    if len(equity) < 2:
        return 0.0
    n_days = (equity.index[-1] - equity.index[0]).days or len(equity)
    years = max(n_days / 365.25, 1 / TRADING_DAYS_PER_YEAR)
    return (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1.0


def max_drawdown(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    running_max = equity.cummax()
    drawdown = equity / running_max - 1.0
    return drawdown.min()


def sharpe_ratio(equity: pd.Series, risk_free_rate=0.0) -> float:
    returns = equity.pct_change().dropna()
    if returns.std() == 0 or returns.empty:
        return 0.0
    excess = returns - risk_free_rate / TRADING_DAYS_PER_YEAR
    return float(excess.mean() / returns.std() * np.sqrt(TRADING_DAYS_PER_YEAR))


def win_rate(trades: pd.DataFrame) -> float:
    """Fraction of round-trip (buy->sell) trades that were profitable.

    Uses FIFO matching per symbol between buy and sell rows in `trades`.
    """
    pnls = _round_trip_pnls(trades)
    if not pnls:
        return 0.0
    wins = sum(1 for p in pnls if p > 0)
    return wins / len(pnls)


def profit_loss_ratio(trades: pd.DataFrame) -> float:
    pnls = _round_trip_pnls(trades)
    gains = [p for p in pnls if p > 0]
    losses = [-p for p in pnls if p < 0]
    if not losses:
        return float("inf") if gains else 0.0
    avg_gain = sum(gains) / len(gains) if gains else 0.0
    avg_loss = sum(losses) / len(losses)
    return avg_gain / avg_loss if avg_loss else 0.0


def _round_trip_pnls(trades: pd.DataFrame):
    if trades is None or trades.empty:
        return []
    pnls = []
    open_lots = {}  # symbol -> list of [price, remaining_volume]
    for _, t in trades.sort_values("datetime").iterrows():
        symbol, side, price, volume = t["symbol"], t["side"], t["price"], t["volume"]
        commission = t.get("commission", 0.0)
        if side == "buy":
            open_lots.setdefault(symbol, []).append([price, volume, commission])
        else:  # sell: FIFO-match against open buy lots
            remaining = volume
            sell_commission_per_share = commission / volume if volume else 0
            lots = open_lots.get(symbol, [])
            while remaining > 0 and lots:
                lot_price, lot_vol, lot_commission = lots[0]
                matched = min(remaining, lot_vol)
                buy_commission_share = lot_commission * (matched / lot_vol) if lot_vol else 0
                pnl = (price - lot_price) * matched - buy_commission_share - sell_commission_per_share * matched
                pnls.append(pnl)
                lot_vol -= matched
                remaining -= matched
                if lot_vol <= 0:
                    lots.pop(0)
                else:
                    lots[0] = [lot_price, lot_vol, lot_commission * (lot_vol / (lot_vol + matched))]
    return pnls


def calc_metrics(equity_curve: pd.DataFrame, trades: pd.DataFrame) -> dict:
    equity = equity_curve["equity"] if "equity" in equity_curve else pd.Series(dtype=float)
    return {
        "total_return": total_return(equity),
        "annualized_return": annualized_return(equity),
        "max_drawdown": max_drawdown(equity),
        "sharpe_ratio": sharpe_ratio(equity),
        "win_rate": win_rate(trades),
        "profit_loss_ratio": profit_loss_ratio(trades),
        "num_trades": 0 if trades is None else len(trades),
    }
