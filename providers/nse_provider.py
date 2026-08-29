import urllib.request
import ssl
import io
import zipfile
import datetime
import polars as pl
import requests
import json
from typing import List, Dict, Any, Optional
from providers.base import BaseProvider

class NSEProvider(BaseProvider):
    """
    Authentic data provider for National Stock Exchange of India (NSE) Equity Derivatives.
    Uses official NSE Contract-wise Price Volume Data and official daily FO Bhavcopy reports.
    Zero synthetic numbers, fake IVs, or simulated prices.
    """
    def __init__(self):
        # In-memory structured cache keyed by query parameters
        self._cache: Dict[str, pl.DataFrame] = {}
        self._bhavcopy_cache: Dict[str, pl.DataFrame] = {}
        
        # Registry of active F&O symbols on NSE
        self.fo_symbols = [
            "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY",
            "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN",
            "BHARTIARTL", "ITC", "LT", "AXISBANK", "TATAMOTORS", "SUNPHARMA",
            "MARUTI", "KOTAKBANK", "COALINDIA", "POWERGRID", "JSWSTEEL", "TITAN"
        ]

        self._session: Optional[requests.Session] = None

    def get_instruments(self, asset_type: str = "DERIVATIVES") -> List[str]:
        return self.fo_symbols

    def _get_session(self) -> requests.Session:
        if self._session is None:
            self._session = requests.Session()
            self._session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Referer': 'https://www.nseindia.com/report-detail/fo_eq_security'
            })
            try:
                self._session.get("https://www.nseindia.com", timeout=10)
            except Exception:
                pass
        return self._session

    def _parse_date(self, date_input: Any) -> datetime.date:
        """
        Exact date parsing: checks datetime.datetime before datetime.date.
        """
        if isinstance(date_input, datetime.datetime):
            return date_input.date()
        if isinstance(date_input, datetime.date):
            return date_input
        if isinstance(date_input, str):
            for fmt in ["%Y-%m-%d", "%d-%b-%Y", "%d-%m-%Y", "%d%b%Y", "%d %b %Y"]:
                try:
                    return datetime.datetime.strptime(date_input.strip(), fmt).date()
                except ValueError:
                    pass
        raise ValueError(f"Unable to parse date: '{date_input}'. Expected format: YYYY-MM-DD or DD-Mon-YYYY.")

    def _download_bhavcopy(self, trading_date_str: str) -> pl.DataFrame:
        """
        Downloads and parses the official daily NSE FO Bhavcopy archive directly from official NSE endpoints.
        Supports both Unified (post-July 2024) and Legacy (pre-July 2024) CSV formats.
        """
        if trading_date_str in self._bhavcopy_cache:
            return self._bhavcopy_cache[trading_date_str]

        date_obj = self._parse_date(trading_date_str)
        if date_obj > datetime.date.today():
            raise ValueError(f"Requested trading date '{trading_date_str}' is in the future. NSE archives only exist for past trading days.")

        day = f"{date_obj.day:02d}"
        month_aaa = date_obj.strftime("%b").upper()
        year = str(date_obj.year)
        ymd = date_obj.strftime("%Y%m%d")

        candidate_urls = [
            f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{ymd}_F_0000.csv.zip",
            f"https://archives.nseindia.com/content/historical/DERIVATIVES/{year}/{month_aaa}/fo{day}{month_aaa}{year}bhav.csv.zip"
        ]

        session = self._get_session()
        zip_data = None
        last_error = None

        for url in candidate_urls:
            try:
                r = session.get(url, timeout=12)
                if r.status_code == 200 and len(r.content) > 1000:
                    zip_data = r.content
                    break
                elif r.status_code == 404:
                    last_error = f"NSE returned 404 Not Found for {url}"
            except Exception as e:
                last_error = str(e)

        if not zip_data:
            raise FileNotFoundError(
                f"Authentic NSE Bhavcopy could not be retrieved for {trading_date_str}. "
                f"Reason: {last_error or 'Exchange archive unavailable'}. "
                f"Please verify that {trading_date_str} was an active NSE trading day."
            )

        # Decompress in-memory
        try:
            with zipfile.ZipFile(io.BytesIO(zip_data)) as z:
                csv_filename = [name for name in z.namelist() if name.endswith('.csv')][0]
                csv_bytes = z.read(csv_filename)
                df = pl.read_csv(csv_bytes, infer_schema_length=10000, ignore_errors=True)
        except Exception as e:
            raise RuntimeError(f"Failed to decompress and parse official NSE Bhavcopy zip archive: {str(e)}")

        rename_dict = {col: col.strip() for col in df.columns}
        df = df.rename(rename_dict)
        self._bhavcopy_cache[trading_date_str] = df
        return df

    def _normalize_dataframe(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Normalizes both Unified and Legacy NSE formats into standard schema.
        Preserves missing fields as NULL (None). Zero synthetic conversions.
        """
        if df.height == 0:
            return pl.DataFrame()

        # Check whether dataframe is in Unified format (post-July 2024) or Legacy format
        is_unified = "TckrSymb" in df.columns or "TradDt" in df.columns

        if is_unified:
            sym_col = "TckrSymb" if "TckrSymb" in df.columns else "SYMBOL"
            trade_dt_col = "TradDt" if "TradDt" in df.columns else "TIMESTAMP"
            exp_dt_col = "XpryDt" if "XpryDt" in df.columns else "EXPIRY_DT"
            inst_col = "FinInstrmTp" if "FinInstrmTp" in df.columns else "INSTRUMENT"
            opt_col = "OptnTp" if "OptnTp" in df.columns else "OPTION_TYP"
            strike_col = "StrkPric" if "StrkPric" in df.columns else "STRIKE_PR"
            open_col = "OpnPric" if "OpnPric" in df.columns else "OPEN"
            high_col = "HghPric" if "HghPric" in df.columns else "HIGH"
            low_col = "LwPric" if "LwPric" in df.columns else "LOW"
            close_col = "ClsPric" if "ClsPric" in df.columns else "CLOSE"
            ltp_col = "LastPric" if "LastPric" in df.columns else "LAST_PR"
            settle_col = "SttlmPric" if "SttlmPric" in df.columns else "SETTLE_PR"
            undrlyg_col = "UndrlygPric" if "UndrlygPric" in df.columns else "UNDERLYING_VALUE"
            vol_col = "TtlTradgVol" if "TtlTradgVol" in df.columns else "CONTRACTS"
            val_col = "TtlTrfVal" if "TtlTrfVal" in df.columns else ("VAL_INLAKH" if "VAL_INLAKH" in df.columns else "VAL_IN_LAKH")
            oi_col = "OpnIntrst" if "OpnIntrst" in df.columns else "OPEN_INT"
            chg_oi_col = "ChngInOpnIntrst" if "ChngInOpnIntrst" in df.columns else "CHG_IN_OI"
        else:
            sym_col = "SYMBOL"
            trade_dt_col = "TIMESTAMP"
            exp_dt_col = "EXPIRY_DT"
            inst_col = "INSTRUMENT"
            opt_col = "OPTION_TYP"
            strike_col = "STRIKE_PR"
            open_col = "OPEN"
            high_col = "HIGH"
            low_col = "LOW"
            close_col = "CLOSE"
            ltp_col = "LAST_PR"
            settle_col = "SETTLE_PR"
            undrlyg_col = "UNDERLYING_VALUE"
            vol_col = "CONTRACTS"
            val_col = "VAL_INLAKH" if "VAL_INLAKH" in df.columns else "VAL_IN_LAKH"
            oi_col = "OPEN_INT"
            chg_oi_col = "CHG_IN_OI"

        # Safe date normalization expressions
        trade_dates = [self._parse_date(d).strftime("%Y-%m-%d") for d in df[trade_dt_col].to_list()]
        exp_dates = [self._parse_date(d).strftime("%Y-%m-%d") for d in df[exp_dt_col].to_list()]

        exprs = [
            pl.col(sym_col).cast(pl.Utf8).alias("Symbol"),
            pl.Series("TradingDate", trade_dates),
            pl.Series("Expiry", exp_dates),
            (pl.col(inst_col).cast(pl.Utf8).alias("Instrument") if inst_col in df.columns else pl.lit(None, dtype=pl.Utf8).alias("Instrument")),
            (pl.col(opt_col).cast(pl.Utf8).alias("OptionType") if opt_col in df.columns else pl.lit(None, dtype=pl.Utf8).alias("OptionType")),
            (pl.col(strike_col).cast(pl.Float64).alias("StrikePrice") if strike_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("StrikePrice")),
            (pl.col(open_col).cast(pl.Float64).alias("Open") if open_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("Open")),
            (pl.col(high_col).cast(pl.Float64).alias("High") if high_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("High")),
            (pl.col(low_col).cast(pl.Float64).alias("Low") if low_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("Low")),
            (pl.col(close_col).cast(pl.Float64).alias("Close") if close_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("Close")),
            (pl.col(ltp_col).cast(pl.Float64).alias("LTP") if ltp_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("LTP")),
            (pl.col(settle_col).cast(pl.Float64).alias("SettlePrice") if settle_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("SettlePrice")),
            (pl.col(undrlyg_col).cast(pl.Float64).alias("UnderlyingValue") if undrlyg_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("UnderlyingValue")),
            (pl.col(vol_col).cast(pl.Float64).alias("Contracts") if vol_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("Contracts")),
            (pl.col(val_col).cast(pl.Float64).alias("Turnover") if val_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("Turnover")),
            (pl.col(oi_col).cast(pl.Float64).alias("OpenInterest") if oi_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("OpenInterest")),
            (pl.col(chg_oi_col).cast(pl.Float64).alias("ChangeInOI") if chg_oi_col in df.columns else pl.lit(None, dtype=pl.Float64).alias("ChangeInOI"))
        ]

        normalized = df.select(exprs)
        return normalized

    def get_historical_options(
        self,
        underlying: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        instrument: str = "OPTIDX",
        expiry: Optional[str] = None,
        option_type: Optional[str] = "Both",
        strike: Optional[str] = "All",
        trading_date: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None
    ) -> pl.DataFrame:
        """
        Retrieves authentic contract-wise historical data over a date range directly from official NSE archives.
        """
        if from_date is None and trading_date is not None:
            from_date = trading_date
        if from_date is None:
            raise ValueError("A valid from_date or trading_date must be provided.")

        if to_date is None:
            to_date = from_date

        from_dt = self._parse_date(from_date)
        to_dt = self._parse_date(to_date)

        from_date_str = from_dt.strftime("%Y-%m-%d")
        to_date_str = to_dt.strftime("%Y-%m-%d")

        cache_key = f"fo_auth_{instrument}_{underlying}_{expiry}_{option_type}_{strike}_{from_date_str}_{to_date_str}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        # Handle single-day vs multi-day date range
        if from_date_str == to_date_str:
            dates_to_query = [from_date_str]
        else:
            dates_to_query = []
            cur_dt = from_dt
            while cur_dt <= to_dt:
                if cur_dt.weekday() < 5: # Mon-Fri
                    dates_to_query.append(cur_dt.strftime("%Y-%m-%d"))
                cur_dt += datetime.timedelta(days=1)

        dfs = []
        for d_str in dates_to_query:
            try:
                bhav_df = self._download_bhavcopy(d_str)
                normalized = self._normalize_dataframe(bhav_df)

                # Filter Symbol
                filtered = normalized.filter(pl.col("Symbol") == underlying)

                # Filter Instrument if applicable
                if instrument and instrument != "All" and "Instrument" in filtered.columns:
                    inst_mapping = {
                        "OPTIDX": ["OPTIDX", "IDO"],
                        "OPTSTK": ["OPTSTK", "STO"],
                        "FUTIDX": ["FUTIDX", "IDF"],
                        "FUTSTK": ["FUTSTK", "STF"]
                    }
                    allowed_inst = inst_mapping.get(instrument, [instrument])
                    filtered = filtered.filter(pl.col("Instrument").is_in(allowed_inst))

                # Filter Expiry
                if expiry and "Expiry" in filtered.columns:
                    exp_formatted = self._parse_date(expiry).strftime("%Y-%m-%d")
                    filtered = filtered.filter(pl.col("Expiry") == exp_formatted)

                # Filter Option Type
                if option_type and option_type != "Both" and "OptionType" in filtered.columns:
                    filtered = filtered.filter(pl.col("OptionType") == option_type)

                # Filter Strike
                if strike and strike != "All" and "StrikePrice" in filtered.columns:
                    try:
                        s_val = float(strike)
                        filtered = filtered.filter(pl.col("StrikePrice") == s_val)
                    except ValueError:
                        pass

                if filtered.height > 0:
                    dfs.append(filtered)
            except Exception:
                pass

        if dfs:
            result_df = pl.concat(dfs).sort("TradingDate")
            self._cache[cache_key] = result_df
            return result_df

        return pl.DataFrame()

    def get_historical_data(self, symbol: str, start_date: str, end_date: str) -> pl.DataFrame:
        """
        Retrieves historical underlying futures price data directly from daily NSE archives.
        """
        start_dt = self._parse_date(start_date)
        end_dt = self._parse_date(end_date)
        
        cur_dt = start_dt
        records = []
        while cur_dt <= end_dt:
            if cur_dt.weekday() < 5:
                dt_str = cur_dt.strftime("%Y-%m-%d")
                try:
                    bhav = self._download_bhavcopy(dt_str)
                    norm = self._normalize_dataframe(bhav)
                    match = norm.filter(
                        (pl.col("Symbol") == symbol) & 
                        (pl.col("Instrument").is_in(["FUTIDX", "FUTSTK", "IDF", "STF"]))
                    )
                    if match.height > 0:
                        first_fut = match.row(0, named=True)
                        records.append({
                            "Date": dt_str,
                            "Open": first_fut.get("Open"),
                            "High": first_fut.get("High"),
                            "Low": first_fut.get("Low"),
                            "Close": first_fut.get("Close"),
                            "Volume": first_fut.get("Contracts")
                        })
                except Exception:
                    pass
            cur_dt += datetime.timedelta(days=1)
            
        if not records:
            return pl.DataFrame()
            
        return pl.DataFrame(records)

    def get_option_chain(
        self,
        symbol: str,
        expiry: Optional[str] = None,
        trading_date: Optional[str] = None
    ) -> pl.DataFrame:
        """
        Constructs an authentic side-by-side Call vs Put options chain for a historical trading date and expiry.
        Validates contract uniqueness before joining.
        """
        if trading_date is None:
            trading_date = datetime.date.today().strftime("%Y-%m-%d")

        trade_dt = self._parse_date(trading_date)
        trade_date_str = trade_dt.strftime("%Y-%m-%d")

        instrument = "OPTIDX" if symbol in ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"] else "OPTSTK"

        df = self.get_historical_options(
            underlying=symbol,
            from_date=trade_date_str,
            to_date=trade_date_str,
            instrument=instrument,
            expiry=expiry,
            option_type="Both",
            strike="All"
        )

        if df.height == 0:
            return pl.DataFrame()

        calls = df.filter(pl.col("OptionType") == "CE")
        puts = df.filter(pl.col("OptionType") == "PE")

        # Validate contract uniqueness on (TradingDate, Symbol, Expiry, StrikePrice)
        calls_unique = calls.unique(subset=["TradingDate", "Symbol", "Expiry", "StrikePrice"])
        puts_unique = puts.unique(subset=["TradingDate", "Symbol", "Expiry", "StrikePrice"])

        chain = calls_unique.join(
            puts_unique,
            on=["TradingDate", "Symbol", "Expiry", "StrikePrice"],
            how="outer",
            suffix="_put"
        )

        chain = chain.rename({
            "OpenInterest": "Call_OI",
            "ChangeInOI": "Call_Change_OI",
            "Contracts": "Call_Volume",
            "Close": "Call_Close",
            "LTP": "Call_LTP",
            "SettlePrice": "Call_SettlePrice",
            "OpenInterest_put": "Put_OI",
            "ChangeInOI_put": "Put_Change_OI",
            "Contracts_put": "Put_Volume",
            "Close_put": "Put_Close",
            "LTP_put": "Put_LTP",
            "SettlePrice_put": "Put_SettlePrice"
        })

        return chain.sort("StrikePrice")

    def get_available_expiries(self, underlying: str, trading_date: str) -> List[str]:
        """
        Extracts authentic expiry dates from the official exchange record for that date.
        """
        trade_dt = self._parse_date(trading_date)
        trade_date_str = trade_dt.strftime("%Y-%m-%d")

        bhav_df = self._download_bhavcopy(trade_date_str)
        norm = self._normalize_dataframe(bhav_df)
        
        filtered = norm.filter(pl.col("Symbol") == underlying)
        if filtered.height == 0:
            return []

        raw_expiries = filtered.select("Expiry").unique().sort("Expiry")["Expiry"].to_list()
        return sorted(list(set(raw_expiries)))

    def get_available_strikes(self, underlying: str, expiry: str, trading_date: str) -> List[float]:
        """
        Extracts authentic strike prices from the official exchange record.
        """
        trade_dt = self._parse_date(trading_date)
        trade_date_str = trade_dt.strftime("%Y-%m-%d")

        bhav_df = self._download_bhavcopy(trade_date_str)
        norm = self._normalize_dataframe(bhav_df)

        exp_formatted = self._parse_date(expiry).strftime("%Y-%m-%d")

        filtered = norm.filter(
            (pl.col("Symbol") == underlying) &
            (pl.col("Expiry") == exp_formatted) &
            (pl.col("StrikePrice").is_not_null())
        )

        if filtered.height == 0:
            return []

        strikes = filtered.select("StrikePrice").unique().sort("StrikePrice")["StrikePrice"].to_list()
        return [float(s) for s in strikes if s is not None]
