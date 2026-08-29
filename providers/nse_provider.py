import urllib.request
import ssl
import io
import zipfile
import datetime
import polars as pl
import requests
from typing import List, Dict, Any
from providers.base import BaseProvider

class NSEProvider(BaseProvider):
    def __init__(self, use_sandbox: bool = False):
        # In-memory cache for loaded authentic Bhavcopies
        self._bhavcopy_cache: Dict[str, pl.DataFrame] = {}
        
        # Registry of active F&O symbols on NSE
        self.fo_symbols = [
            "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY",
            "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN",
            "BHARTIARTL", "ITC", "LT", "AXISBANK", "TATAMOTORS", "SUNPHARMA",
            "MARUTI", "KOTAKBANK", "COALINDIA", "POWERGRID", "JSWSTEEL", "TITAN"
        ]

    def get_instruments(self, asset_type: str) -> List[str]:
        return self.fo_symbols

    def _parse_date(self, date_input: Any) -> datetime.date:
        if isinstance(date_input, datetime.date):
            return date_input
        if isinstance(date_input, datetime.datetime):
            return date_input.date()
        if isinstance(date_input, str):
            for fmt in ["%Y-%m-%d", "%d-%b-%Y", "%d-%m-%Y", "%d%b%Y"]:
                try:
                    return datetime.datetime.strptime(date_input.strip(), fmt).date()
                except ValueError:
                    pass
        raise ValueError(f"Unable to parse date: {date_input}")

    def _download_bhavcopy(self, trading_date_str: str) -> pl.DataFrame:
        """
        Downloads authentic daily NSE FO Bhavcopy archive directly from official NSE endpoints.
        No synthetic numbers are generated.
        """
        if trading_date_str in self._bhavcopy_cache:
            return self._bhavcopy_cache[trading_date_str]

        date_obj = self._parse_date(trading_date_str)
        if date_obj > datetime.date.today():
            raise ValueError(f"Requested trading date {trading_date_str} is in the future. NSE archives only exist for past trading days.")

        day = f"{date_obj.day:02d}"
        month_aaa = date_obj.strftime("%b").upper()
        year = str(date_obj.year)
        ymd = date_obj.strftime("%Y%m%d")

        # Official NSE derivative bhavcopy endpoints
        candidate_urls = [
            f"https://archives.nseindia.com/content/historical/DERIVATIVES/{year}/{month_aaa}/fo{day}{month_aaa}{year}bhav.csv.zip",
            f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{ymd}_F_0000.csv.zip"
        ]

        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }

        zip_data = None
        last_error = None
        session = requests.Session()

        for url in candidate_urls:
            try:
                r = session.get(url, headers=headers, timeout=12)
                if r.status_code == 200 and len(r.content) > 1000:
                    zip_data = r.content
                    break
                elif r.status_code == 404:
                    last_error = f"NSE returned 404 Not Found for URL: {url}"
            except Exception as e:
                last_error = str(e)

        if not zip_data:
            raise FileNotFoundError(
                f"Authentic NSE Bhavcopy could not be retrieved for {trading_date_str}. "
                f"Reason: {last_error or 'Exchange server returned no data'}. "
                f"Please verify that {trading_date_str} was a regular NSE trading session (not a weekend or market holiday)."
            )

        # Decompress CSV strictly in memory
        try:
            with zipfile.ZipFile(io.BytesIO(zip_data)) as z:
                csv_filename = [name for name in z.namelist() if name.endswith('.csv')][0]
                csv_bytes = z.read(csv_filename)
                df = pl.read_csv(csv_bytes)
        except Exception as e:
            raise RuntimeError(f"Failed to decompress and parse official NSE Bhavcopy zip archive: {str(e)}")

        rename_dict = {col: col.strip() for col in df.columns}
        df = df.rename(rename_dict)
        self._bhavcopy_cache[trading_date_str] = df
        return df

    def get_historical_data(self, symbol: str, start_date: str, end_date: str) -> pl.DataFrame:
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
        df = self._download_bhavcopy(trading_date)

        if "SYMBOL" not in df.columns:
            return []

        filtered = df.filter(
            (pl.col("SYMBOL") == underlying) & 
            (pl.col("INSTRUMENT").is_in(["OPTIDX", "OPTSTK"]))
        )
        
        if filtered.height == 0:
            return []

        expiries = filtered.select("EXPIRY_DT").unique().sort("EXPIRY_DT")
        raw_list = expiries["EXPIRY_DT"].to_list()
        
        formatted_list = []
        for dt_str in raw_list:
            try:
                parsed_dt = datetime.datetime.strptime(dt_str.strip(), "%d-%b-%Y").date()
                formatted_list.append(parsed_dt.strftime("%Y-%m-%d"))
            except ValueError:
                formatted_list.append(dt_str)
                
        try:
            formatted_list.sort(key=lambda d: datetime.datetime.strptime(d, "%Y-%m-%d"))
        except ValueError:
            formatted_list.sort()
            
        return formatted_list

    def get_available_strikes(self, underlying: str, expiry: str, trading_date: str) -> List[float]:
        df = self._download_bhavcopy(trading_date)

        if "SYMBOL" not in df.columns:
            return []

        expiry_dt = self._parse_date(expiry)
        expiry_formatted_nse = expiry_dt.strftime("%d-%b-%Y").upper()

        filtered = df.filter(
            (pl.col("SYMBOL") == underlying) & 
            (pl.col("INSTRUMENT").is_in(["OPTIDX", "OPTSTK"])) &
            ((pl.col("EXPIRY_DT").str.to_uppercase() == expiry_formatted_nse) | (pl.col("EXPIRY_DT") == expiry))
        )
        
        if filtered.height == 0:
            return []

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
        Retrieves real, authentic options records from official NSE Bhavcopy.
        """
        df = self._download_bhavcopy(trading_date)

        filtered = df.filter(
            (pl.col("SYMBOL") == underlying) & 
            (pl.col("INSTRUMENT").is_in(["OPTIDX", "OPTSTK"]))
        )

        if filtered.height == 0:
            return pl.DataFrame()

        if expiry:
            expiry_dt = self._parse_date(expiry)
            expiry_formatted_nse = expiry_dt.strftime("%d-%b-%Y").upper()
            filtered = filtered.filter(
                (pl.col("EXPIRY_DT").str.to_uppercase() == expiry_formatted_nse) | 
                (pl.col("EXPIRY_DT") == expiry)
            )

        if option_type != "Both":
            filtered = filtered.filter(pl.col("OPTION_TYP") == option_type)

        if strike != "All" and strike is not None:
            try:
                strike_val = float(strike)
                filtered = filtered.filter(pl.col("STRIKE_PR").cast(pl.Float64) == strike_val)
            except ValueError:
                pass

        if filtered.height == 0:
            return pl.DataFrame()

        # Parse Expiry & Trading Date from authentic records
        exp_parsed = []
        for dt_str in filtered["EXPIRY_DT"].to_list():
            try:
                dt_obj = datetime.datetime.strptime(dt_str.strip(), "%d-%b-%Y").date()
                exp_parsed.append(dt_obj.strftime("%Y-%m-%d"))
            except ValueError:
                exp_parsed.append(dt_str)
                
        trade_parsed = []
        for dt_str in filtered["TIMESTAMP"].to_list():
            try:
                dt_obj = datetime.datetime.strptime(dt_str.strip(), "%d-%b-%Y").date()
                trade_parsed.append(dt_obj.strftime("%Y-%m-%d"))
            except ValueError:
                trade_parsed.append(dt_str)

        # Real Exchange Price Mapping:
        # In official NSE Bhavcopy, CLOSE is closing traded price. If no trade took place (0 contracts), SETTLE_PR is exchange settlement price.
        close_col = pl.col("CLOSE").cast(pl.Float64) if "CLOSE" in filtered.columns else pl.lit(0.0)
        settle_col = pl.col("SETTLE_PR").cast(pl.Float64) if "SETTLE_PR" in filtered.columns else close_col
        
        ltp_expr = pl.when(close_col > 0.0).then(close_col).otherwise(settle_col).alias("LTP")
        vol_expr = pl.col("CONTRACTS").cast(pl.Float64).alias("Volume") if "CONTRACTS" in filtered.columns else pl.lit(0.0).alias("Volume")
        oi_expr = pl.col("OPEN_INT").cast(pl.Float64).alias("OpenInterest") if "OPEN_INT" in filtered.columns else pl.lit(0.0).alias("OpenInterest")
        chg_oi_expr = pl.col("CHG_IN_OI").cast(pl.Float64).alias("CHG_IN_OI") if "CHG_IN_OI" in filtered.columns else pl.lit(0.0).alias("CHG_IN_OI")

        normalized_df = filtered.with_columns([
            pl.col("STRIKE_PR").cast(pl.Float64).alias("StrikePrice"),
            pl.Series("Expiry", exp_parsed),
            pl.col("OPTION_TYP").alias("Type"),
            ltp_expr,
            vol_expr,
            oi_expr,
            chg_oi_expr,
            pl.lit(0.0).alias("ImpliedVolatility"),
            pl.Series("TradingDate", trade_parsed)
        ])

        return normalized_df

    def get_option_chain(self, symbol: str, expiry: str = None) -> pl.DataFrame:
        return pl.DataFrame()
