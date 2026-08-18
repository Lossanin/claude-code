"""Scorer: turns a backtest run's (equity_curve, trades) into a pass/fail
verdict against configurable thresholds.

Distinct from `tdxquant.observability.metrics.calc_metrics` (which just
computes the raw numbers): a scorer's job is to judge those numbers, the
way an eval framework's scorer judges a model's output.
"""
from dataclasses import dataclass, field

from tdxquant.observability.metrics import calc_metrics


@dataclass
class Thresholds:
    """A strategy "passes" this eval if it clears every threshold here.

    Defaults are deliberately loose sanity checks, not investment advice —
    tune them per strategy before trusting the pass/fail verdict.
    """

    min_sharpe: float = 0.0
    max_drawdown_floor: float = -0.40   # equity must not fall more than 40% from peak
    min_win_rate: float = 0.0
    min_trades: int = 1


@dataclass
class ScoreResult:
    metrics: dict
    checks: dict = field(default_factory=dict)
    passed: bool = False

    def summary(self) -> str:
        lines = [f"{'PASS' if self.passed else 'FAIL'} — {self.metrics['num_trades']} trades"]
        for name, ok in self.checks.items():
            lines.append(f"  [{'x' if ok else ' '}] {name}")
        return "\n".join(lines)


def score_backtest(equity_curve, trades, thresholds: Thresholds = None) -> ScoreResult:
    thresholds = thresholds or Thresholds()
    metrics = calc_metrics(equity_curve, trades)

    checks = {
        f"sharpe_ratio >= {thresholds.min_sharpe}": metrics["sharpe_ratio"] >= thresholds.min_sharpe,
        f"max_drawdown >= {thresholds.max_drawdown_floor}": metrics["max_drawdown"] >= thresholds.max_drawdown_floor,
        f"win_rate >= {thresholds.min_win_rate}": metrics["win_rate"] >= thresholds.min_win_rate,
        f"num_trades >= {thresholds.min_trades}": metrics["num_trades"] >= thresholds.min_trades,
    }
    return ScoreResult(metrics=metrics, checks=checks, passed=all(checks.values()))
