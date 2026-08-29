import yfinance as yf
import pandas as pd
import polars as pl
import datetime
from typing import List
from providers.base import BaseProvider

class YFinanceProvider(BaseProvider):
    def __init__(self):
        # Clean registries of popular symbols for easy search/autocomplete
        self.registries = {
            "Stock": {
                "India (NSE)": ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "TATAMOTORS.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS", "AXISBANK.NS", "MARUTI.NS", "SUNPHARMA.NS", "KOTAKBANK.NS", "WIPRO.NS"],
                "United States (NYSE/NASDAQ)": ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA", "META", "NFLX", "AMD", "INTC", "BRK-B", "JPM", "V", "DIS"]
            },
            "Index": {
                "India (NSE/BSE)": ["^NSEI", "^BSESN", "^NSEBANK", "^CNXIT"],
                "United States": ["^GSPC", "^IXIC", "^DJI", "^RUT"],
                "Global": ["^FTSE", "^N225", "^HSI", "^GDAXI"]
            },
            "Future": {
                "Commodities/Index": ["CL=F", "GC=F", "SI=F", "NG=F", "ES=F", "NQ=F", "YM=F", "RTY=F"]
            }
        }

    def get_instruments(self, asset_type: str) -> List[str]:
        """
        Returns a list of commonly tracked symbols.
        """
        symbols = []
        if asset_type in self.registries:
            subcats = self.registries[asset_type]
            if isinstance(subcats, dict):
                for cat, sym_list in subcats.items():
                    symbols.extend(sym_list)
            else:
                symbols.extend(subcats)
        return symbols

    def get_historical_data(self, symbol: str, start_date: str, end_date: str) -> pl.DataFrame:
        """
        Retrieve historical OHLCV data.
        """
        # Download from yfinance
        df = yf.download(symbol, start=start_date, end=end_date, progress=False)
        
        if df.empty:
            return pl.DataFrame()
            
        # Flatten MultiIndex columns if present (can happen in yf.download)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
            
        df = df.reset_index()
        
        # Ensure standard column names
        df = df.rename(columns={
            "Date": "Date", 
            "Open": "Open", 
            "High": "High", 
            "Low": "Low", 
            "Close": "Close", 
            "Volume": "Volume"
        })
        
        # Keep only core columns and drop missing rows
        df = df[["Date", "Open", "High", "Low", "Close", "Volume"]].dropna()
        
        # Convert Date to string YYYY-MM-DD for consistency
        df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
        
        # Convert to Polars DataFrame
        return pl.from_pandas(df)

    def get_option_chain(self, symbol: str, expiry: str = None) -> pl.DataFrame:
        """
        Retrieve option chain for a given symbol and optional expiry.
        """
        ticker = yf.Ticker(symbol)
        
        try:
            expiries = ticker.options
        except Exception:
            return pl.DataFrame()
            
        if not expiries:
            return pl.DataFrame()
            
        if expiry is None or expiry not in expiries:
            expiry = expiries[0] # Fallback to nearest expiry
            
        try:
            chain = ticker.option_chain(expiry)
        except Exception:
            return pl.DataFrame()
            
        calls = chain.calls
        puts = chain.puts
        
        # Add Type and Expiry fields
        calls["Type"] = "CE"
        calls["Expiry"] = expiry
        
        puts["Type"] = "PE"
        puts["Expiry"] = expiry
        
        # Combine calls and puts
        combined_df = pd.concat([calls, puts], ignore_index=True)
        
        # Rename standard columns
        rename_map = {
            "strike": "StrikePrice",
            "lastPrice": "LTP",
            "volume": "Volume",
            "openInterest": "OpenInterest",
            "impliedVolatility": "ImpliedVolatility"
        }
        
        # Fill missing key fields
        for col in rename_map.keys():
            if col not in combined_df.columns:
                combined_df[col] = 0.0
                
        combined_df = combined_df.rename(columns=rename_map)
        
        # Filter and select standard columns
        selected_cols = ["StrikePrice", "Expiry", "Type", "LTP", "Volume", "OpenInterest", "ImpliedVolatility"]
        combined_df = combined_df[selected_cols].fillna(0.0)
        
        # Convert to Polars DataFrame
        return pl.from_pandas(combined_df)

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
        """yfinance doesn't natively support querying historical expired option chains."""
        return pl.DataFrame()

    def get_available_expiries(self, underlying: str, trading_date: str) -> List[str]:
        """yfinance does not archive expiries for historical trading dates."""
        return []

    def get_available_strikes(self, underlying: str, expiry: str, trading_date: str) -> List[float]:
        """yfinance does not archive strikes for historical trading dates."""
        return []
