import numpy as np
import polars as pl
from typing import Dict, Any, List, Tuple

def run_monte_carlo(current_price: float, mean_return: float, volatility: float, horizon_days: int, num_paths: int = 1000) -> np.ndarray:
    """
    Generate Monte Carlo price paths.
    Formula: S_t = S_{t-1} * exp((mu - 0.5 * sigma^2) * dt + sigma * Z_t)
    where dt = 1 (daily steps) and Z_t ~ N(0, 1).
    """
    dt = 1.0  # Daily step
    # Daily returns parameters
    mu = mean_return
    sigma = volatility
    
    # Pre-allocate paths matrix: rows = time steps, cols = paths
    paths = np.zeros((horizon_days + 1, num_paths))
    paths[0, :] = current_price
    
    # Generate random daily shocks
    shocks = np.random.standard_normal((horizon_days, num_paths))
    
    for t in range(1, horizon_days + 1):
        # Calculate next step for all paths simultaneously
        exponent = (mu - 0.5 * (sigma ** 2)) * dt + sigma * np.sqrt(dt) * shocks[t - 1, :]
        paths[t, :] = paths[t - 1, :] * np.exp(exponent)
        
    return paths

def calculate_statistical_forecast(df: pl.DataFrame, horizon_days: int = 21, num_paths: int = 1000) -> Dict[str, Any]:
    """
    Calculate expected parameters (High, Low, Midpoint, Probability Ranges)
    using historical statistics and Monte Carlo simulation.
    All returned values are explicitly labeled as model/statistical estimates.
    """
    if df.height <= 5:
        # Graceful fallback for empty/short series
        return {
            "error": "Insufficient historical data for forecasting.",
            "disclaimer": "DISCLAIMER: All values are model-based statistical estimates and do not guarantee future performance."
        }
        
    current_price = float(df["Close"][-1])
    
    # Calculate daily log returns
    prev_close = df["Close"].shift(1)
    log_returns = (df["Close"] / prev_close.fill_null(df["Close"])).log()
    log_returns_clean = log_returns.drop_nans().drop_nulls()
    
    # Historical stats (daily)
    daily_mu = float(log_returns_clean.mean() or 0.0)
    daily_sigma = float(log_returns_clean.std() or 0.0)
    
    if daily_sigma == 0.0:
        daily_sigma = 0.01  # Safe default if std is zero
        
    # Annualized stats
    ann_mu = daily_mu * 252
    ann_sigma = daily_sigma * np.sqrt(252)
    
    # Run Monte Carlo paths
    paths = run_monte_carlo(current_price, daily_mu, daily_sigma, horizon_days, num_paths)
    
    # Extract path endings (endpoints)
    endpoints = paths[-1, :]
    
    # Path-dependent extremes (expected highest and lowest prices reached during the period)
    path_highs = np.max(paths, axis=0)
    path_lows = np.min(paths, axis=0)
    
    expected_high = float(np.mean(path_highs))
    expected_low = float(np.mean(path_lows))
    expected_midpoint = float(np.mean(endpoints))
    
    # Confidence intervals from endpoint distributions
    ci_68_low = float(np.percentile(endpoints, 16))
    ci_68_high = float(np.percentile(endpoints, 84))
    
    ci_95_low = float(np.percentile(endpoints, 2.5))
    ci_95_high = float(np.percentile(endpoints, 97.5))
    
    # Max expected drawdown during the forecast horizon
    drawdowns = []
    for p in range(num_paths):
        path = paths[:, p]
        peak = np.maximum.accumulate(path)
        dd = (path - peak) / peak
        drawdowns.append(np.min(dd))
    expected_max_drawdown = float(np.mean(drawdowns)) * 100 # percentage
    
    return {
        "current_price": current_price,
        "model_estimated_high": round(expected_high, 2),
        "model_estimated_low": round(expected_low, 2),
        "model_estimated_midpoint": round(expected_midpoint, 2),
        "model_estimated_return_pct": round(((expected_midpoint - current_price) / current_price) * 100, 2),
        "historical_annualized_volatility_pct": round(ann_sigma * 100, 2),
        "model_confidence_interval_68": (round(ci_68_low, 2), round(ci_68_high, 2)),
        "model_confidence_interval_95": (round(ci_95_low, 2), round(ci_95_high, 2)),
        "model_estimated_max_drawdown_pct": round(expected_max_drawdown, 2),
        "monte_carlo_paths": paths, # Include for plotting
        "label": "STATISTICAL FORECAST MODEL (ESTIMATES ONLY)",
        "disclaimer": "IMPORTANT DISCLAIMER: This forecast is generated using statistical probability models based on historical parameters. It represents statistical tendencies and NOT guaranteed future performance or market directions. Options and derivatives trading involves high risk."
    }
