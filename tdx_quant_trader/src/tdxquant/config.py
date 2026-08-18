"""Global configuration for tdxquant, loaded from environment / .env.

All settings have defaults, so nothing here is required to get started;
override via a `.env` file (see `.env.example`) or real environment
variables prefixed `TDXQUANT_`.
"""
import os
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# A handful of public, historically-stable Tongdaxin (TDX) market-data
# servers. MarketDataClient tries them in order and uses the first one
# that connects.
_DEFAULT_HQ_SERVERS = [
    ("119.147.212.81", 7709),
    ("115.238.56.198", 7709),
    ("218.75.126.9", 7709),
    ("60.12.136.250", 7709),
    ("124.71.187.122", 7709),
    ("116.205.163.254", 7709),
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TDXQUANT_",
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    hq_servers: list = _DEFAULT_HQ_SERVERS
    connect_timeout: int = 10

    data_dir: Path = BASE_DIR / "data"
    db_path: Path | None = None
    log_dir: Path = BASE_DIR / "logs"

    # A single pytdx request returns at most this many bars.
    max_bars_per_request: int = 800

    # China A-share trading costs used by the backtest / paper broker.
    commission_rate: float = 0.00025   # broker commission, both sides
    min_commission: float = 5.0        # minimum commission per trade (yuan)
    stamp_tax_rate: float = 0.001      # stamp duty, sell side only

    @field_validator("hq_servers", mode="before")
    @classmethod
    def _parse_servers(cls, v):
        if isinstance(v, str):
            pairs = []
            for item in v.split(","):
                item = item.strip()
                if not item:
                    continue
                host, port = item.split(":")
                pairs.append((host, int(port)))
            return pairs
        return v

    @property
    def resolved_db_path(self) -> Path:
        return self.db_path or (self.data_dir / "tdxquant.sqlite3")

    def ensure_dirs(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir, self.log_dir


settings = Settings()

# Backwards-compatible module-level aliases used across the codebase.
DEFAULT_HQ_SERVERS = settings.hq_servers
CONNECT_TIMEOUT = settings.connect_timeout
DATA_DIR = str(settings.data_dir)
DB_PATH = str(settings.resolved_db_path)
MAX_BARS_PER_REQUEST = settings.max_bars_per_request
COMMISSION_RATE = settings.commission_rate
MIN_COMMISSION = settings.min_commission
STAMP_TAX_RATE = settings.stamp_tax_rate


def ensure_data_dir():
    settings.ensure_dirs()
    return DATA_DIR
