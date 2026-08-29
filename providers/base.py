from abc import ABC, abstractmethod
import polars as pl
from typing import List

class BaseProvider(ABC):
    @abstractmethod
    def get_instruments(self, asset_type: str) -> List[str]:
        """
        Retrieve available instruments for a given asset type ('Stock', 'Index', 'Future', 'Option').
        Returns list of symbols.
        """
        pass

    @abstractmethod
    def get_historical_data(self, symbol: str, start_date: str, end_date: str) -> pl.DataFrame:
        """
        Retrieve historical price data for a symbol between start_date and end_date (YYYY-MM-DD).
        Returns a Polars DataFrame with standard columns: Date, Open, High, Low, Close, Volume.
        """
        pass

    @abstractmethod
    def get_option_chain(self, symbol: str, expiry: str = None) -> pl.DataFrame:
        """
        Retrieve option chain data for a symbol and optionally a specific expiry (YYYY-MM-DD).
        Returns a Polars DataFrame with columns: StrikePrice, Expiry, Type (CE/PE), LTP, Volume, OpenInterest, ImpliedVolatility.
        """
        pass

    @abstractmethod
    def get_historical_options(
        self, 
        underlying: str, 
        trading_date: str, 
        expiry: str = None, 
        option_type: str = "Both", 
        strike: str = "All", 
        start_time: str = None, 
        end_time: str = None
    ) -> pl.DataFrame:
        """
        Retrieve historical option chain data from a specific trading date.
        """
        pass

    @abstractmethod
    def get_available_expiries(self, underlying: str, trading_date: str) -> List[str]:
        """
        Retrieve all available expiries for an underlying on a given trading date.
        """
        pass

    @abstractmethod
    def get_available_strikes(self, underlying: str, expiry: str, trading_date: str) -> List[float]:
        """
        Retrieve all available strikes for a given underlying, expiry and trading date.
        """
        pass
