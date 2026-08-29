import polars as pl
import numpy as np

def calculate_sma(df: pl.DataFrame, column: str, window: int) -> pl.DataFrame:
    """Calculate Simple Moving Average."""
    if df.height < window:
        return df.with_columns(pl.lit(None).alias(f"SMA_{window}"))
    return df.with_columns(
        pl.col(column).rolling_mean(window_size=window).alias(f"SMA_{window}")
    )

def calculate_ema(df: pl.DataFrame, column: str, window: int) -> pl.DataFrame:
    """Calculate Exponential Moving Average."""
    if df.height == 0:
        return df
    # Polars doesn't have an native ewm method directly in rolling, we can calculate it using pandas or manually.
    # To keep it robust, we'll convert temporarily to pandas for EWM and back to Polars.
    pd_series = df[column].to_pandas()
    ewm_series = pd_series.ewm(span=window, adjust=False).mean()
    return df.with_columns(
        pl.Series(f"EMA_{window}", ewm_series)
    )

def calculate_rsi(df: pl.DataFrame, column: str = "Close", window: int = 14) -> pl.DataFrame:
    """Calculate Relative Strength Index (RSI)."""
    if df.height <= window:
        return df.with_columns(pl.lit(50.0).alias("RSI"))
    
    # Calculate price change
    diff = df[column].diff()
    
    # Gain and Loss
    gain = pl.when(diff > 0).then(diff).otherwise(0.0)
    loss = pl.when(diff < 0).then(-diff).otherwise(0.0)
    
    # Temporary columns for gain/loss
    temp_df = df.with_columns([
        gain.alias("_gain"),
        loss.alias("_loss")
    ])
    
    # Convert to pandas for Wilder's smoothing EMA which is standard for RSI
    pd_df = temp_df.select(["_gain", "_loss"]).to_pandas()
    avg_gain = pd_df["_gain"].ewm(alpha=1/window, adjust=False).mean()
    avg_loss = pd_df["_loss"].ewm(alpha=1/window, adjust=False).mean()
    
    rs = avg_gain / (avg_loss + 1e-10)
    rsi = 100 - (100 / (1 + rs))
    
    return df.with_columns(
        pl.Series("RSI", rsi)
    )

def calculate_macd(df: pl.DataFrame, column: str = "Close", fast_window: int = 12, slow_window: int = 26, signal_window: int = 9) -> pl.DataFrame:
    """Calculate MACD (Moving Average Convergence Divergence) and Signal line."""
    if df.height < slow_window:
        return df.with_columns([
            pl.lit(0.0).alias("MACD"),
            pl.lit(0.0).alias("MACD_Signal"),
            pl.lit(0.0).alias("MACD_Hist")
        ])
        
    pd_col = df[column].to_pandas()
    fast_ema = pd_col.ewm(span=fast_window, adjust=False).mean()
    slow_ema = pd_col.ewm(span=slow_window, adjust=False).mean()
    macd = fast_ema - slow_ema
    signal = macd.ewm(span=signal_window, adjust=False).mean()
    hist = macd - signal
    
    return df.with_columns([
        pl.Series("MACD", macd),
        pl.Series("MACD_Signal", signal),
        pl.Series("MACD_Hist", hist)
    ])

def calculate_atr(df: pl.DataFrame, window: int = 14) -> pl.DataFrame:
    """Calculate Average True Range (ATR)."""
    if df.height <= 1:
        return df.with_columns(pl.lit(0.0).alias("ATR"))
        
    # Standard True Range: max(H-L, abs(H-prev_C), abs(L-prev_C))
    prev_close = df["Close"].shift(1)
    
    tr1 = df["High"] - df["Low"]
    tr2 = (df["High"] - prev_close).abs()
    tr3 = (df["Low"] - prev_close).abs()
    
    # Align shapes
    tr = pl.max_horizontal([tr1, tr2.fill_null(0), tr3.fill_null(0)])
    
    temp_df = df.with_columns(tr.alias("_tr"))
    pd_tr = temp_df["_tr"].to_pandas()
    atr = pd_tr.ewm(alpha=1/window, adjust=False).mean()
    
    return df.with_columns(
        pl.Series("ATR", atr)
    )

def calculate_volatility(df: pl.DataFrame, window: int = 20) -> pl.DataFrame:
    """
    Calculate Historical Volatility (annualized) and Rolling Volatility (annualized).
    Assumes 252 trading days per year.
    """
    if df.height <= 2:
        return df.with_columns([
            pl.lit(0.0).alias("Hist_Vol"),
            pl.lit(0.0).alias("Rolling_Vol")
        ])
        
    # Calculate log returns
    prev_close = df["Close"].shift(1)
    log_ret = (df["Close"] / prev_close.fill_null(df["Close"])).log()
    
    # Replace any infs or nans from log(0)
    log_ret_filled = pl.when(log_ret.is_nan() | log_ret.is_infinite()).then(0.0).otherwise(log_ret)
    
    # Base DataFrame with Log Returns
    temp_df = df.with_columns(log_ret_filled.alias("_log_ret"))
    
    # Overall historical volatility (standard deviation of all returns * sqrt(252))
    overall_std = temp_df["_log_ret"].std()
    overall_vol = (overall_std if overall_std is not None else 0.0) * np.sqrt(252)
    
    # Rolling volatility
    rolling_std = temp_df["_log_ret"].rolling_std(window_size=window)
    rolling_vol = rolling_std.fill_null(overall_std or 0.0) * np.sqrt(252)
    
    return df.with_columns([
        pl.lit(overall_vol).alias("Hist_Vol"),
        rolling_vol.alias("Rolling_Vol")
    ])

def calculate_drawdown(df: pl.DataFrame, column: str = "Close") -> pl.DataFrame:
    """Calculate drawdown percentage from peak."""
    if df.height == 0:
        return df
    
    cum_max = df[column].cum_max()
    drawdown = (df[column] - cum_max) / cum_max
    
    return df.with_columns([
        cum_max.alias("Peak"),
        drawdown.alias("Drawdown")
    ])

def calculate_futures_basis(futures_df: pl.DataFrame, spot_df: pl.DataFrame) -> pl.DataFrame:
    """
    Align futures and spot price, then calculate basis.
    Basis = Futures Price - Spot Price
    """
    if futures_df.height == 0 or spot_df.height == 0:
        return pl.DataFrame()
        
    # Join on Date
    joined = futures_df.join(spot_df, on="Date", suffix="_spot")
    
    joined = joined.with_columns([
        (pl.col("Close") - pl.col("Close_spot")).alias("Basis"),
        ((pl.col("Close") - pl.col("Close_spot")) / pl.col("Close_spot") * 100).alias("Contango_Pct")
    ])
    
    return joined
