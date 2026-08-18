"""Helpers for mapping A-share style symbols to the TDX market/code pair.

TDX identifies every instrument by a (market, code) pair, where market is
0 for Shenzhen and 1 for Shanghai. Most users think in terms of familiar
6-digit codes (with or without an exchange suffix like ".SZ"/".SH"), so
these helpers translate between the two.
"""
import re

MARKET_SZ = 0
MARKET_SH = 1

_CODE_RE = re.compile(r"^(\d{6})(?:\.(SZ|SH|sz|sh))?$")


def normalize_code(symbol: str) -> str:
    """Return the bare 6-digit code, stripping any exchange suffix."""
    m = _CODE_RE.match(symbol.strip())
    if not m:
        raise ValueError(f"Unrecognized A-share symbol: {symbol!r}")
    return m.group(1)


def guess_market(symbol: str) -> int:
    """Infer the TDX market id (0=SZ, 1=SH) for a 6-digit A-share code.

    Covers the common prefixes:
      - Shanghai (market=1): 60xxxx (main board), 68xxxx (STAR market),
        90xxxx (B-share)
      - Shenzhen (market=0): 00xxxx (main board), 30xxxx (ChiNext),
        20xxxx (B-share)
      - Beijing exchange (43/83/87/920xxxx) is not covered by the
        classic TDX hq market ids and is intentionally left unsupported.
    """
    m = _CODE_RE.match(symbol.strip())
    if m and m.group(2):
        suffix = m.group(2).upper()
        return MARKET_SH if suffix == "SH" else MARKET_SZ

    code = normalize_code(symbol)
    prefix = code[:2]
    if prefix in ("60", "68", "90"):
        return MARKET_SH
    if prefix in ("00", "30", "20"):
        return MARKET_SZ
    raise ValueError(
        f"Cannot infer market for code {symbol!r}; pass market explicitly "
        f"(e.g. via a .SZ/.SH suffix) — Beijing Exchange codes are not "
        f"supported by the classic TDX market-data protocol."
    )


def to_market_code(symbol: str):
    """Return (market, code) for a symbol like '600519', '000001.SZ'."""
    return guess_market(symbol), normalize_code(symbol)
