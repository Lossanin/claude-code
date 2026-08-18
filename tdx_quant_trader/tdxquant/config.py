"""Global configuration for tdxquant.

Values here are defaults; override by editing this file or by passing
explicit arguments to the classes that use them.
"""
import os

# A handful of public, historically-stable Tongdaxin (TDX) market-data
# servers. pytdx will try them in order and use the first one that
# connects; `MarketDataClient` also lets you pass your own list.
DEFAULT_HQ_SERVERS = [
    ("119.147.212.81", 7709),
    ("115.238.56.198", 7709),
    ("218.75.126.9", 7709),
    ("60.12.136.250", 7709),
    ("124.71.187.122", 7709),
    ("116.205.163.254", 7709),
]

CONNECT_TIMEOUT = 10

# Where local data (SQLite db, logs, equity curves) is stored.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "var")
DB_PATH = os.path.join(DATA_DIR, "tdxquant.sqlite3")

# A single pytdx request returns at most this many bars.
MAX_BARS_PER_REQUEST = 800

# China A-share trading costs used by the backtest / paper broker.
COMMISSION_RATE = 0.00025   # broker commission, both sides
MIN_COMMISSION = 5.0        # minimum commission per trade (yuan)
STAMP_TAX_RATE = 0.001      # stamp duty, sell side only


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)
    return DATA_DIR
