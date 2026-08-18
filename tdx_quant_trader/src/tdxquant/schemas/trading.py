"""Structured contracts for trading state: fills, equity, strategy params."""
import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict


class Trade(BaseModel):
    """A single executed fill, as recorded by any broker (backtest/paper/live)."""

    datetime: dt.datetime
    symbol: str
    side: Literal["buy", "sell"]
    price: float
    volume: int
    commission: float = 0.0
    order_id: Optional[str] = None


class EquityPoint(BaseModel):
    """One point on an account's equity curve."""

    datetime: dt.datetime
    cash: float
    position_value: float
    equity: float


class StrategyParams(BaseModel):
    """Common tunables shared by the bundled example strategies.

    `extra="allow"` so a strategy can accept ad-hoc params beyond this
    common set without needing a new model per strategy.
    """

    model_config = ConfigDict(extra="allow")

    fast: int = 5
    slow: int = 20
    lot: int = 1000
    period: int = 14
    oversold: float = 30.0
    overbought: float = 70.0
