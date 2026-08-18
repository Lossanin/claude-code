"""Structured contracts for market data crossing an I/O boundary
(pytdx responses, stored K-line rows, live quote polls)."""
from pydantic import BaseModel, ConfigDict, Field


class Bar(BaseModel):
    """One OHLCV candle, at whatever frequency it was fetched."""

    open: float
    high: float
    low: float
    close: float
    vol: float = 0.0
    amount: float = 0.0

    def to_dict(self) -> dict:
        return self.model_dump()


class Quote(BaseModel):
    """A real-time snapshot quote, as returned by MarketDataClient.get_quotes."""

    model_config = ConfigDict(extra="ignore")

    symbol: str
    price: float = Field(default=0.0, description="last traded price")
    last_close: float = 0.0
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    vol: float = 0.0

    @classmethod
    def from_row(cls, row) -> "Quote":
        """Build a Quote from a pandas Series row of MarketDataClient.get_quotes()."""
        price = float(row.get("price") or row.get("last_close") or 0)
        return cls(
            symbol=row["symbol"],
            price=price,
            last_close=float(row.get("last_close", 0) or 0),
            open=float(row.get("open", price) or price),
            high=float(row.get("high", price) or price),
            low=float(row.get("low", price) or price),
            vol=float(row.get("vol", 0) or 0),
        )

    def is_tradeable(self) -> bool:
        return self.price > 0

    def to_bar(self) -> Bar:
        return Bar(open=self.open, high=self.high, low=self.low, close=self.price, vol=self.vol)
