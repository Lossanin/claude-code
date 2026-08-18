"""Broker interface shared by PaperBroker and TdxLiveBroker.

Matches `tdxquant.agents.executor.BacktestEngine`'s public surface so a
`Strategy` (agents/planner.py) can run against any of the three unmodified.
"""
from abc import ABC, abstractmethod


class BrokerBase(ABC):
    @abstractmethod
    def buy(self, symbol, price, volume):
        ...

    @abstractmethod
    def sell(self, symbol, price, volume):
        ...

    @abstractmethod
    def get_position(self, symbol) -> int:
        ...

    @abstractmethod
    def get_cash(self) -> float:
        ...

    @abstractmethod
    def get_equity(self, prices=None) -> float:
        ...
