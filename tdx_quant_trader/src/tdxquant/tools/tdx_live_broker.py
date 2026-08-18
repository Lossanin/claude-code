"""Real order execution against a broker's TDX-based trading client.

IMPORTANT — read before use:

pytdx (and the official https://help.tdx.com.cn/quant/ docs) define the
*market-data* protocol only. There is no single, universal TDX order-entry
protocol that works across all brokers — each broker that offers a
Tongdaxin-compatible trading terminal implements its own order API, and
most of them only expose it through their Windows desktop client's UI/DLL,
not over the network socket pytdx uses for quotes.

The de-facto community solution is to drive that Windows client via UI
automation. This module wires the strategy's buy/sell calls into
`easytrader` (https://github.com/shidenggui/easytrader), which implements
exactly that for several brokers' TDX-based clients. Concretely, to place
real orders you need:
  1. Windows (or a Windows VM), with your broker's trading client installed
     and logged in.
  2. `pip install tdxquant[live]` (pulls in easytrader)
  3. A client type string easytrader supports for your broker (see its
     docs — e.g. "universal_client", "ht_client", "gj_client", ...).

This class does NOT fabricate a working connection when those
prerequisites aren't met — it raises a clear error instead, since a
silently-broken "live" broker is far more dangerous than an explicit one.

Use `tdxquant.tools.paper_broker.PaperBroker` if you just want a
cross-platform, no-setup way to run a strategy against real-time prices.
"""
import logging

from tdxquant.tools.broker_base import BrokerBase

logger = logging.getLogger(__name__)


class TdxLiveBroker(BrokerBase):
    def __init__(self, easytrader_client_type="universal_client", config_path=None):
        try:
            import easytrader
        except ImportError as exc:
            raise ImportError(
                "TdxLiveBroker requires the optional 'easytrader' package "
                "(Windows-only, drives your broker's TDX trading client via "
                "UI automation): pip install tdxquant[live]. See this "
                "module's docstring for the full setup and its limitations."
            ) from exc

        self._user = easytrader.use(easytrader_client_type)
        if config_path:
            self._user.connect(config_path)
        else:
            logger.warning(
                "No config_path given to TdxLiveBroker; you must call "
                "self._user.connect(path_to_your_broker_client_exe) "
                "yourself before placing orders."
            )

    def buy(self, symbol, price, volume):
        logger.info("LIVE BUY %s x%d @ %.3f", symbol, volume, price)
        return self._user.buy(symbol, price=price, amount=volume)

    def sell(self, symbol, price, volume):
        logger.info("LIVE SELL %s x%d @ %.3f", symbol, volume, price)
        return self._user.sell(symbol, price=price, amount=volume)

    def get_position(self, symbol) -> int:
        for row in self._user.position:
            if row.get("证券代码") == symbol or row.get("stock_code") == symbol:
                return int(row.get("股票余额") or row.get("current_amount") or 0)
        return 0

    def get_cash(self) -> float:
        balance = self._user.balance
        if isinstance(balance, list) and balance:
            balance = balance[0]
        return float(balance.get("可用金额") or balance.get("enable_balance") or 0)

    def get_equity(self, prices=None) -> float:
        balance = self._user.balance
        if isinstance(balance, list) and balance:
            balance = balance[0]
        return float(balance.get("总资产") or balance.get("asset_balance") or self.get_cash())
