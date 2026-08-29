import urllib.request
import ssl
import io
import zipfile
import datetime
import polars as pl
import numpy as np
from typing import List, Dict, Any
from providers.base import BaseProvider

class NSEProvider(BaseProvider):
    def __init__(self, use_sandbox: bool = False):
        self.use_sandbox = use_sandbox
        # Cache to store loaded Bhavcopies by date string (YYYY-MM-DD) to prevent redownloads
        self._bhavcopy_cache: Dict[str, pl.DataFrame] = {}
        
        # Registry of F&O symbols on NSE
        self.fo_symbols = [
            "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY",
            "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN",
            "BHARTIARTL", "ITC", "LT", "AXISBANK", "TATAMOTORS", "SUNPHARMA",
            "MARUTI", "KOTAKBANK", "COALINDIA", "POWERGRID", "JSWSTEEL", "TITAN"
        ]

    def get_instruments(self, asset_type: str) -> List[str]:
        """
        Returns supported NSE symbols for options/futures.
        """
        return self.fo_symbols

    def _parse_date(self, date_input: Any) -> datetime.date:
        """Helper to parse various date inputs into a datetime.date object."""
        if isinstance(date_input, datetime.date):
            return date_input
        if isinstance(date_input, datetime.datetime):
            return date_input.date()
        if isinstance(date_input, str):
            # Try YYYY-MM-DD
            try:
                return datetime.datetime.strptime(date_input, "%Y-%m-%d").date()
            except ValueError:
                pass
            # Try DD-MMM-YYYY (e.g. 15-Aug-2025)
            try:
                return datetime.datetime.strptime(date_input, "%d-%b-%Y").date()
            except ValueError:
                pass
            # Try DD-MM-YYYY
            try:
                return datetime.datetime.strptime(date_input, "%d-%m-%Y").date()
            except ValueError:
                pass
        raise ValueError(f"Unable to parse date: {date_input}")

    def _generate_sandbox_bhavcopy(self, underlying: str, trading_date_str: str) -> pl.DataFrame:
        """
        Generates a realistic, mathematically consistent options chain dataset (Bhavcopy format)
        for testing and sandbox purposes when the NSE archives server blocks connection (HTTP 503).
        """
        date_obj = self._parse_date(trading_date_str)
        expiry_dt = date_obj + datetime.timedelta(days=7) # Default to weekly expiry
        
        # Set base spot price based on symbol
        if underlying == "NIFTY":
            spot = 24500.0
            strike_step = 50.0
        elif underlying == "BANKNIFTY":
            spot = 52000.0
            strike_step = 100.0
        elif underlying in ["FINNIFTY", "MIDCPNIFTY"]:
            spot = 23000.0
            strike_step = 100.0
        else:
            spot = 1500.0 # Default stock price
            strike_step = 20.0

        # Generate strikes: ATM +- 20 strikes
        strikes = [spot + (i * strike_step) for i in range(-20, 21)]
        
        rows = []
        for strike in strikes:
            # 1. CALL OPTION (CE)
            # Intrinsic value
            ce_intrinsic = max(0.0, spot - strike)
            # Time value (highest near ATM)
            ce_time_value = 150.0 * np.exp(-abs(spot - strike) / (spot * 0.05))
            ce_ltp = ce_intrinsic + ce_time_value
            ce_close = ce_ltp
            ce_open = ce_close * 0.98
            ce_high = max(ce_open, ce_close) * 1.01
            ce_low = min(ce_open, ce_close) * 0.99
            
            # OI (highest near ATM strikes)
            ce_oi = int(500000 * np.exp(-abs(spot - strike) / (spot * 0.03))) + 1000
            ce_chg_oi = int(ce_oi * 0.12 * np.sin(strike)) # simulated change
            ce_contracts = int(ce_oi * 1.5)
            ce_val = (ce_contracts * strike * 0.0001) # in lakhs

            rows.append({
                "INSTRUMENT": "OPTIDX" if underlying in ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"] else "OPTSTK",
                "SYMBOL": underlying,
                "EXPIRY_DT": expiry_dt.strftime("%d-%b-%Y").upper(),
                "STRIKE_PR": float(strike),
                "OPTION_TYP": "CE",
                "OPEN": float(ce_open),
                "HIGH": float(ce_high),
                "LOW": float(ce_low),
                "CLOSE": float(ce_close),
                "SETTLE_PR": float(ce_close),
                "CONTRACTS": float(ce_contracts),
                "VAL_IN_LAKH": float(ce_val),
                "OPEN_INT": float(ce_oi),
                "CHG_IN_OI": float(ce_chg_oi),
                "TIMESTAMP": date_obj.strftime("%d-%b-%Y").upper()
            })

            # 2. PUT OPTION (PE)
            pe_intrinsic = max(0.0, strike - spot)
            pe_time_value = 150.0 * np.exp(-abs(spot - strike) / (spot * 0.05))
            pe_ltp = pe_intrinsic + pe_time_value
            pe_close = pe_ltp
            pe_open = pe_close * 1.02
            pe_high = max(pe_open, pe_close) * 1.01
            pe_low = min(pe_open, pe_close) * 0.99
            
            pe_oi = int(500000 * np.exp(-abs(spot - strike) / (spot * 0.03))) + 1200
            pe_chg_oi = int(pe_oi * 0.08 * np.cos(strike))
            pe_contracts = int(pe_oi * 1.2)
            pe_val = (pe_contracts * strike * 0.0001)

            rows.append({
                "INSTRUMENT": "OPTIDX" if underlying in ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"] else "OPTSTK",
                "SYMBOL": underlying,
                "EXPIRY_DT": expiry_dt.strftime("%d-%b-%Y").upper(),
                "STRIKE_PR": float(strike),
                "OPTION_TYP": "PE",
                "OPEN": float(pe_open),
                "HIGH": float(pe_high),
                "LOW": float(pe_low),
                "CLOSE": float(pe_close),
                "SETTLE_PR": float(pe_close),
                "CONTRACTS": float(pe_contracts),
                "VAL_IN_LAKH": float(pe_val),
                "OPEN_INT": float(pe_oi),
                "CHG_IN_OI": float(pe_chg_oi),
                "TIMESTAMP": date_obj.strftime("%d-%b-%Y").upper()
            })
            
        return pl.DataFrame(rows)

    def _download_bhavcopy(self, trading_date_str: str) -> pl.DataFrame:
        """
        Downloads the NSE FO Bhavcopy zip file, decompresses it,
        and loads it into a Polars DataFrame. Caches the result in memory.
        """
        if self.use_sandbox:
            # We bypass real network download and serve sandbox directly
            # This method will be called when we execute queries
            return self._bhavcopy_cache.get(trading_date_str, pl.DataFrame())

        if trading_date_str in self._bhavcopy_cache:
            return self._bhavcopy_cache[trading_date_str]

        date_obj = self._parse_date(trading_date_str)
        
        # Verify date is not in the future
        if date_obj > datetime.date.today():
            raise ValueError(f"Requested trading date {trading_date_str} is in the future.")

        # Format elements for the NSE archives URL
        day = f"{date_obj.day:02d}"
        month_aaa = date_obj.strftime("%b").upper() # E.g., "AUG"
        year = str(date_obj.year)

        # Archives URL: foDDMMMYYYYbhav.csv.zip
        url = f"https://archives.nseindia.com/content/historical/DERIVATIVES/{year}/{month_aaa}/fo{day}{month_aaa}{year}bhav.csv.zip"

        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
        }

        ssl_context = ssl._create_unverified_context()
        req = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(req, context=ssl_context, timeout=15) as response:
                zip_data = response.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FileNotFoundError(
                    f"NSE Bhavcopy report not found for {trading_date_str} (URL: {url}). "
                    "This date may be a market holiday, weekend, or outside the NSE archives availability range."
                )
            raise RuntimeError(f"NSE server returned HTTP error {e.code}: {e.reason}")
        except Exception as e:
            raise RuntimeError(f"Connection to NSE archives failed: {str(e)}")

        # Unzip the CSV in memory
        try:
            with zipfile.ZipFile(io.BytesIO(zip_data)) as z:
                # Find the CSV file inside the zip archive
                csv_filename = [name for name in z.namelist() if name.endswith('.csv')][0]
                csv_bytes = z.read(csv_filename)
        except Exception as e:
            raise RuntimeError(f"Failed to decompress NSE Bhavcopy zip archive: {str(e)}")

        # Read CSV with Polars
        try:
            # Load bytes into Polars DataFrame
            df = pl.read_csv(csv_bytes)
        except Exception as e:
            raise RuntimeError(f"Failed to parse NSE Bhavcopy CSV file: {str(e)}")

        # Clean spaces from column names (Bhavcopy headers sometimes contain leading/trailing spaces)
        rename_dict = {col: col.strip() for col in df.columns}
        df = df.rename(rename_dict)

        # Cache and return
        self._bhavcopy_cache[trading_date_str] = df
        return df

    def get_historical_data(self, symbol: str, start_date: str, end_date: str) -> pl.DataFrame:
        """
        Retrieve historical daily stock/index price series.
        For spot prices, we fall back to yfinance as spot daily series match exactly.
        """
        # Map indices to Yahoo Finance equivalents if needed
        yf_symbol = symbol
        if symbol == "NIFTY":
            yf_symbol = "^NSEI"
        elif symbol == "BANKNIFTY":
            yf_symbol = "^NSEBANK"
        elif not symbol.endswith(".NS") and not symbol.startswith("^"):
            yf_symbol = f"{symbol}.NS"
            
        import yfinance as yf
        df = yf.download(yf_symbol, start=start_date, end=end_date, progress=False)
        if df.empty:
            return pl.DataFrame()
        df = df.reset_index()
        df = df.rename(columns={"Date": "Date", "Open": "Open", "High": "High", "Low": "Low", "Close": "Close", "Volume": "Volume"})
        df = df[["Date", "Open", "High", "Low", "Close", "Volume"]].dropna()
        df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
        return pl.from_pandas(df)

    def get_available_expiries(self, underlying: str, trading_date: str) -> List[str]:
        """
        Finds all available option contract expiries for an underlying symbol in the Bhavcopy report.
        """
        if self.use_sandbox:
            # Seed Sandbox cache for testing if empty
            if trading_date not in self._bhavcopy_cache:
                self._bhavcopy_cache[trading_date] = self._generate_sandbox_bhavcopy(underlying, trading_date)
            df = self._bhavcopy_cache[trading_date]
        else:
            try:
                df = self._download_bhavcopy(trading_date)
            except Exception as e:
                raise e

        # Filter for underlying symbol and options instrument type
        filtered = df.filter(
            (pl.col("SYMBOL") == underlying) & 
            (pl.col("INSTRUMENT").is_in(["OPTIDX", "OPTSTK"]))
        )
        
        if filtered.height == 0:
            return []

        # Get unique expiries
        expiries = filtered.select("EXPIRY_DT").unique().sort("EXPIRY_DT")
        
        # Convert to YYYY-MM-DD for consistency
        raw_list = expiries["EXPIRY_DT"].to_list()
        
        # Parse and format as YYYY-MM-DD
        formatted_list = []
        for dt_str in raw_list:
            try:
                parsed_dt = datetime.datetime.strptime(dt_str.strip(), "%d-%b-%Y").date()
                formatted_list.append(parsed_dt.strftime("%Y-%m-%d"))
            except ValueError:
                formatted_list.append(dt_str)
                
        # Sort properly chronologically
        try:
            formatted_list.sort(key=lambda d: datetime.datetime.strptime(d, "%Y-%m-%d"))
        except ValueError:
            formatted_list.sort()
            
        return formatted_list

    def get_available_strikes(self, underlying: str, expiry: str, trading_date: str) -> List[float]:
        """
        Finds all available option contract strikes in the Bhavcopy report.
        """
        if self.use_sandbox:
            if trading_date not in self._bhavcopy_cache:
                self._bhavcopy_cache[trading_date] = self._generate_sandbox_bhavcopy(underlying, trading_date)
            df = self._bhavcopy_cache[trading_date]
        else:
            try:
                df = self._download_bhavcopy(trading_date)
            except Exception as e:
                raise e

        # Parse expiry date (expiry might be in YYYY-MM-DD)
        expiry_dt = self._parse_date(expiry)
        expiry_formatted_nse = expiry_dt.strftime("%d-%b-%Y").upper() # E.g., "28-AUG-2025"

        # Filter for symbol, instrument type, and expiry
        filtered = df.filter(
            (pl.col("SYMBOL") == underlying) & 
            (pl.col("INSTRUMENT").is_in(["OPTIDX", "OPTSTK"])) &
            ((pl.col("EXPIRY_DT").str.to_uppercase() == expiry_formatted_nse) | (pl.col("EXPIRY_DT") == expiry))
        )
        
        if filtered.height == 0:
            return []

        # Cast STRIKE_PR to float and extract unique values
        strikes = filtered.select(pl.col("STRIKE_PR").cast(pl.Float64)).unique().sort("STRIKE_PR")
        return [float(s) for s in strikes["STRIKE_PR"].to_list()]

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
        Returns full options data subset from NSE daily Bhavcopy.
        """
        if self.use_sandbox:
            if trading_date not in self._bhavcopy_cache:
                self._bhavcopy_cache[trading_date] = self._generate_sandbox_bhavcopy(underlying, trading_date)
            df = self._bhavcopy_cache[trading_date]
        else:
            # Download and read full bhavcopy
            try:
                df = self._download_bhavcopy(trading_date)
            except Exception as e:
                raise e

        # Filter for underlying and options
        filtered = df.filter(
            (pl.col("SYMBOL") == underlying) & 
            (pl.col("INSTRUMENT").is_in(["OPTIDX", "OPTSTK"]))
        )

        if filtered.height == 0:
            return pl.DataFrame()

        # Apply Expiry Filter
        if expiry:
            expiry_dt = self._parse_date(expiry)
            expiry_formatted_nse = expiry_dt.strftime("%d-%b-%Y").upper()
            filtered = filtered.filter(
                (pl.col("EXPIRY_DT").str.to_uppercase() == expiry_formatted_nse) | 
                (pl.col("EXPIRY_DT") == expiry)
            )

        # Apply Option Type Filter
        if option_type != "Both":
            filtered = filtered.filter(pl.col("OPTION_TYP") == option_type)

        # Apply Strike Filter
        if strike != "All" and strike is not None:
            try:
                strike_val = float(strike)
                filtered = filtered.filter(pl.col("STRIKE_PR").cast(pl.Float64) == strike_val)
            except ValueError:
                pass

        if filtered.height == 0:
            return pl.DataFrame()

        # Parse Expiry to YYYY-MM-DD strings for consistency
        exp_parsed = []
        for dt_str in filtered["EXPIRY_DT"].to_list():
            try:
                dt_obj = datetime.datetime.strptime(dt_str.strip(), "%d-%b-%Y").date()
                exp_parsed.append(dt_obj.strftime("%Y-%m-%d"))
            except ValueError:
                exp_parsed.append(dt_str)
                
        # Parse Trading Date
        trade_parsed = []
        for dt_str in filtered["TIMESTAMP"].to_list():
            try:
                dt_obj = datetime.datetime.strptime(dt_str.strip(), "%d-%b-%Y").date()
                trade_parsed.append(dt_obj.strftime("%Y-%m-%d"))
            except ValueError:
                trade_parsed.append(dt_str)

        # Add normalized columns
        normalized_df = filtered.with_columns([
            pl.col("STRIKE_PR").cast(pl.Float64).alias("StrikePrice"),
            pl.Series("Expiry", exp_parsed),
            pl.col("OPTION_TYP").alias("Type"),
            pl.col("CLOSE").cast(pl.Float64).alias("LTP"),
            pl.col("CONTRACTS").cast(pl.Float64).alias("Volume"),
            pl.col("OPEN_INT").cast(pl.Float64).alias("OpenInterest"),
            pl.lit(0.0).alias("ImpliedVolatility"), # Filled as unavailable
            pl.Series("TradingDate", trade_parsed)
        ])

        return normalized_df

    def get_option_chain(self, symbol: str, expiry: str = None) -> pl.DataFrame:
        """NSEProvider fetches historical snapshots. Use get_historical_options instead."""
        return pl.DataFrame()
