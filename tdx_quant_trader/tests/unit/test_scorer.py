from evals.datasets.synthetic import make_trend_reversal_series
from evals.scorers.strategy_scorer import Thresholds, score_backtest
from tdxquant.agents.executor import BacktestEngine
from tdxquant.agents.strategies.ma_cross import MACrossStrategy


def test_score_backtest_on_synthetic_trend():
    data = {"SYNTH": make_trend_reversal_series()}
    engine = BacktestEngine(data, initial_cash=100_000)
    results = engine.run(MACrossStrategy, symbols=["SYNTH"], params={"fast": 5, "slow": 20, "lot": 1000})

    result = score_backtest(results["equity_curve"], results["trades"])
    assert result.metrics["num_trades"] >= 1
    assert isinstance(result.passed, bool)


def test_score_backtest_fails_strict_thresholds():
    data = {"SYNTH": make_trend_reversal_series()}
    engine = BacktestEngine(data, initial_cash=100_000)
    results = engine.run(MACrossStrategy, symbols=["SYNTH"], params={"fast": 5, "slow": 20, "lot": 1000})

    impossible = Thresholds(min_sharpe=999, max_drawdown_floor=0.0, min_win_rate=1.1, min_trades=999)
    result = score_backtest(results["equity_curve"], results["trades"], impossible)
    assert result.passed is False
    assert not all(result.checks.values())
