import pytest

from tdxquant.utils.symbols import guess_market, normalize_code, to_market_code


def test_normalize_code_strips_suffix():
    assert normalize_code("600519.SH") == "600519"
    assert normalize_code("000001.sz") == "000001"
    assert normalize_code("300750") == "300750"


def test_guess_market_shanghai():
    assert guess_market("600519") == 1
    assert guess_market("688981") == 1


def test_guess_market_shenzhen():
    assert guess_market("000001") == 0
    assert guess_market("300750") == 0


def test_guess_market_suffix_overrides_prefix_heuristic():
    assert guess_market("000001.SH") == 1


def test_to_market_code():
    assert to_market_code("600519") == (1, "600519")
    assert to_market_code("000001.SZ") == (0, "000001")


def test_invalid_symbol_raises():
    with pytest.raises(ValueError):
        normalize_code("not-a-code")


def test_unsupported_market_prefix_raises():
    with pytest.raises(ValueError):
        guess_market("920001")
