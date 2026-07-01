import datetime
import pandas as pd
import yfinance as yf
import pandas_market_calendars as mcal
import urllib.request
import ssl
import io
import argparse
import sys

def get_fo_tickers():
    """
    Dynamically fetches the latest NSE F&O underlying stocks from Zerodha Kite instruments API.
    Bypasses macOS SSL issues and filters out standard index symbols.
    """
    url = "https://api.kite.trade/instruments"
    print("Step 1: Dynamically fetching active NSE F&O stocks list from Zerodha Kite...")
    
    # Bypass macOS certificate verification issues
    ssl_context = ssl._create_unverified_context()
    
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, context=ssl_context) as response:
            csv_data = response.read().decode('utf-8')
        
        df_inst = pd.read_csv(io.StringIO(csv_data))
        
        # Filter for active stock futures in NSE (exchange NFO)
        nfo_fut = df_inst[df_inst['segment'] == 'NFO-FUT']
        
        # Standard index symbols to exclude from stock-level tracking
        indices_to_exclude = {'NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'NIFTYNXT50'}
        
        # Extract unique underlying stock symbols
        all_names = set(nfo_fut['name'].dropna().unique())
        stock_symbols = sorted(list(all_names - indices_to_exclude))
        
        print(f"Successfully retrieved {len(stock_symbols)} active F&O stock symbols.")
        return stock_symbols
    except Exception as e:
        print(f"Error fetching symbols: {e}")
        print("Falling back to a standard list of major F&O stocks...")
        # Comprehensive fallback list of F&O stocks if API is offline
        return ["RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "BHARTIARTL", "LICI", "ITC", "LT", "HINDUNILVR", "AXISBANK", "TATAMOTORS", "ADANIENT", "SUNPHARMA", "MARUTI", "TRENT", "NTPC", "KOTAKBANK", "ONGC", "COALINDIA", "POWERGRID", "JSWSTEEL", "TITAN", "ULTRACEMCO", "HCLTECH", "M&M", "HINDALCO", "GRASIM", "WIPRO", "ADANIPORTS", "BPCL", "JIOFIN", "BAJFINANCE", "BAJAJFINSV", "NESTLEIND", "DRREDDY", "CIPLA", "BEL", "HAL", "SBI-LIFE", "ADANIPOWER"]

def calculate_extremes(start_date, end_date, symbols, source="yfinance", progress_callback=None):
    """
    Core calculation engine: fetches historical data, calculates monthly highs and lows,
    determines the sequence of extremes, and counts the trading and calendar days between them.
    Supports an optional progress_callback(current, total, message).
    """
    tickers = [f"{sym}.NS" for sym in symbols]
    today = datetime.date.today()
    
    df_data = None
    tv = None

    if source == "yfinance":
        # Download from Yahoo Finance (end date in yfinance is exclusive, so we add 1 day)
        download_end = end_date + datetime.timedelta(days=1)
        if progress_callback:
            progress_callback(0, len(symbols), "Downloading data from Yahoo Finance...")
        else:
            print(f"\nStep 2: Downloading daily historical data for {len(tickers)} symbols via yfinance...")
        
        try:
            df_data = yf.download(
                tickers,
                start=start_date.strftime("%Y-%m-%d"),
                end=download_end.strftime("%Y-%m-%d"),
                group_by='ticker',
                progress=(progress_callback is None)
            )
        except Exception as e:
            raise RuntimeError(f"Failed to download data: {e}")

        if df_data.empty:
            raise ValueError("Error: No price data returned from Yahoo Finance.")
            
    elif source == "tradingview":
        if progress_callback:
            progress_callback(0, len(symbols), "Preparing TradingView connection...")
        else:
            print(f"\nStep 2: Preparing TradingView connection...")
            
        import ssl
        try:
            import websocket
            orig = websocket.create_connection
            websocket.create_connection = lambda *a, **k: orig(*a, **{**k, 'sslopt': {**k.get('sslopt', {}), 'cert_reqs': ssl.CERT_NONE, 'check_hostname': False}})
        except ImportError:
            raise ImportError(
                "Error: 'websocket-client' library is not installed. Install using:\n"
                "pip install websocket-client"
            )
        except Exception as e:
            if not progress_callback:
                print(f"Warning: Could not apply WebSocket SSL bypass: {e}")

        try:
            from tvDatafeed import TvDatafeed
            tv = TvDatafeed()
        except ImportError:
            raise ImportError(
                "Error: tvDatafeed library is not installed. Install using:\n"
                "pip install git+https://github.com/rongardF/tvdatafeed.git"
            )

    if not progress_callback:
        print("\nStep 3: Calculating monthly extremes and counting trading/calendar days between them...")
    
    nse_cal = mcal.get_calendar('NSE')
    output_data = []

    def get_ticker_dfs():
        nonlocal tv
        if source == "yfinance":
            if isinstance(df_data.columns, pd.MultiIndex):
                available_tickers = df_data.columns.get_level_values(0).unique()
            else:
                available_tickers = [tickers[0]] if tickers else []
            
            for idx, t in enumerate(tickers):
                sym = t.replace(".NS", "")
                if progress_callback:
                    progress_callback(idx + 1, len(tickers), f"Processing {sym}...")
                if t not in available_tickers:
                    continue
                if isinstance(df_data.columns, pd.MultiIndex):
                    ticker_df = df_data[t].dropna(subset=['High', 'Low'])
                else:
                    ticker_df = df_data.dropna(subset=['High', 'Low'])
                yield sym, ticker_df
        else:
            # tradingview
            from tvDatafeed import Interval, TvDatafeed
            import time
            days_back = (today - start_date).days
            n_bars = max(100, int(days_back * 1.5))
            
            for idx, sym in enumerate(symbols):
                if progress_callback:
                    progress_callback(idx + 1, len(symbols), f"Fetching and processing {sym}...")
                elif idx % 10 == 0 or idx == len(symbols) - 1:
                    print(f"  [{idx+1}/{len(symbols)}] Fetching {sym}...")
                
                df_stock = None
                for attempt in range(3):
                    try:
                        df_stock = tv.get_hist(symbol=sym, exchange='NSE', interval=Interval.in_daily, n_bars=n_bars)
                        if df_stock is not None and not df_stock.empty:
                            break
                    except Exception:
                        pass
                    
                    # Re-instantiate tvdatafeed to auto-heal connection
                    time.sleep(1)
                    try:
                        tv = TvDatafeed()
                    except Exception:
                        pass
                
                if df_stock is None or df_stock.empty:
                    continue
                
                time.sleep(0.1)  # avoid rate limits
                
                df_stock.columns = [col.capitalize() for col in df_stock.columns]
                ticker_df = df_stock.dropna(subset=['High', 'Low'])
                ticker_df = ticker_df[(ticker_df.index.date >= start_date) & (ticker_df.index.date <= end_date)]
                yield sym, ticker_df

    success_count = 0
    
    for sym, ticker_df in get_ticker_dfs():
        if ticker_df.empty:
            continue

        try:
            high_val = float(ticker_df['High'].max())
            low_val = float(ticker_df['Low'].min())
            
            high_date_ts = ticker_df['High'].idxmax()
            low_date_ts = ticker_df['Low'].idxmin()
            
            high_date = high_date_ts.date() if hasattr(high_date_ts, 'date') else high_date_ts
            low_date = low_date_ts.date() if hasattr(low_date_ts, 'date') else low_date_ts
            
            calendar_days = abs((high_date - low_date).days)
            
            d1, d2 = min(high_date, low_date), max(high_date, low_date)
            if d1 == d2:
                trading_days = 0
            else:
                trading_days_schedule = nse_cal.schedule(start_date=d1, end_date=d2)
                trading_days = len(trading_days_schedule) - 1
                if trading_days < 0:
                    trading_days = 0

            if high_date < low_date:
                sequence = "High occurred before Low"
            elif low_date < high_date:
                sequence = "Low occurred before High"
            else:
                sequence = "High & Low on same day"

            output_data.append({
                "Ticker": sym,
                "Monthly High Price (₹)": round(high_val, 2),
                "High Date": high_date.strftime("%Y-%m-%d"),
                "Monthly Low Price (₹)": round(low_val, 2),
                "Low Date": low_date.strftime("%Y-%m-%d"),
                "Trading Days Between": trading_days,
                "Calendar Days Between": calendar_days,
                "Sequence": sequence
            })
            success_count += 1
        except Exception as e:
            if not progress_callback:
                print(f"Skipping {sym} due to computation error: {e}")

    if not output_data:
        raise ValueError("No stock data was successfully processed.")

    return pd.DataFrame(output_data)

def main():
    parser = argparse.ArgumentParser(description="Extract Monthly High/Low prices, exact dates, and calendar/trading days for NSE F&O stocks.")
    parser.add_argument("-m", "--month", type=int, help="Target month (1-12). If not specified, defaults to last completed month.")
    parser.add_argument("-y", "--year", type=int, help="Target year (e.g. 2026). If not specified, defaults to last completed month's year.")
    parser.add_argument("-c", "--current", action="store_true", help="Track current month to date.")
    parser.add_argument("-s", "--source", choices=["yfinance", "tradingview"], default="yfinance", help="Data source to use (default: yfinance).")
    args = parser.parse_args()

    # Determine date range
    today = datetime.date.today()
    
    if args.current:
        # Current month to date
        start_date = today.replace(day=1)
        end_date = today
        month_label = start_date.strftime("%B %Y")
        print(f"Target Period: Current month to date ({month_label}: {start_date} to {end_date})")
    elif args.month and args.year:
        # Custom month
        try:
            start_date = datetime.date(args.year, args.month, 1)
            if args.month == 12:
                end_date = datetime.date(args.year + 1, 1, 1) - datetime.timedelta(days=1)
            else:
                end_date = datetime.date(args.year, args.month + 1, 1) - datetime.timedelta(days=1)
            month_label = start_date.strftime("%B %Y")
            print(f"Target Period: Custom Month ({month_label}: {start_date} to {end_date})")
        except ValueError as e:
            print(f"Invalid month/year provided: {e}")
            sys.exit(1)
    else:
        # Default to previous full calendar month
        first_of_this_month = today.replace(day=1)
        end_date = first_of_this_month - datetime.timedelta(days=1)
        start_date = end_date.replace(day=1)
        month_label = start_date.strftime("%B %Y")
        print(f"Target Period: Last full completed calendar month ({month_label}: {start_date} to {end_date})")

    # Fetch active stocks
    symbols = get_fo_tickers()

    try:
        result_df = calculate_extremes(
            start_date=start_date,
            end_date=end_date,
            symbols=symbols,
            source=args.source
        )
    except Exception as e:
        print(f"Error during calculations: {e}")
        sys.exit(1)
    
    # Save as CSV file (fully Excel-compatible)
    month_suffix = start_date.strftime("%B_%Y").lower()
    output_filename = f"fno_extremes_tracker_{month_suffix}_{args.source}.csv"
    result_df.to_csv(output_filename, index=False)
    
    excel_saved = False
    output_xlsx = f"fno_extremes_tracker_{month_suffix}_{args.source}.xlsx"
    try:
        import openpyxl
        result_df.to_excel(output_xlsx, index=False)
        excel_saved = True
    except ImportError:
        pass
    
    print("\n" + "="*50)
    print(f"SUCCESS: Analysis Completed for target period: {month_label} ({args.source.upper()})")
    print(f"Processed: {len(result_df)} stocks successfully.")
    if excel_saved:
        print(f"Excel Sheets generated: '{output_filename}' and '{output_xlsx}'")
    else:
        print(f"Excel Sheet generated: '{output_filename}' (CSV format)")
    print("="*50)

if __name__ == "__main__":
    main()
