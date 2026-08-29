import polars as pl

def build_side_by_side_chain(df: pl.DataFrame) -> pl.DataFrame:
    """
    Transforms a flat Polars DataFrame containing options records into a 
    standard side-by-side calls vs puts option chain.
    Columns expected: StrikePrice, Type (CE/PE), LTP, Volume, OpenInterest.
    Optional columns: CHG_IN_OI, ImpliedVolatility.
    """
    if df.height == 0:
        return pl.DataFrame()

    # Split into Calls and Puts
    calls = df.filter(pl.col("Type") == "CE")
    puts = df.filter(pl.col("Type") == "PE")

    # Define join columns
    # We join on StrikePrice. If Expiry is also present and has multiple values, we join on both.
    join_cols = ["StrikePrice"]
    if "Expiry" in df.columns and df.select("Expiry").n_unique() > 1:
        join_cols.append("Expiry")

    # Perform outer join to ensure we don't miss any strikes that exist only as CE or PE
    chain = calls.join(puts, on=join_cols, how="outer", suffix="_put")

    # Clean up column names after join. 
    # Left table columns will retain their names (which represent Calls), while right table columns get suffix '_put'.
    # Let's map standard Call fields to clear aliases
    rename_map = {}
    
    # Standard fields for Calls
    call_cols = ["LTP", "Volume", "OpenInterest", "ImpliedVolatility", "CHG_IN_OI"]
    for col in call_cols:
        if col in chain.columns:
            rename_map[col] = f"Call_{col}"
            
    # Standard fields for Puts (suffix '_put')
    for col in call_cols:
        col_put = f"{col}_put"
        if col_put in chain.columns:
            rename_map[col_put] = f"Put_{col}"

    chain = chain.rename(rename_map)

    # Fill nulls for Calls/Puts numeric values if a strike was missing one side
    numeric_cols = [
        "Call_LTP", "Call_Volume", "Call_OpenInterest", "Call_ImpliedVolatility", "Call_CHG_IN_OI",
        "Put_LTP", "Put_Volume", "Put_OpenInterest", "Put_ImpliedVolatility", "Put_CHG_IN_OI"
    ]
    
    fill_exprs = []
    for col in numeric_cols:
        if col in chain.columns:
            fill_exprs.append(pl.col(col).fill_null(0.0))
            
    if fill_exprs:
        chain = chain.with_columns(fill_exprs)

    # Sort by StrikePrice ascending
    chain = chain.sort("StrikePrice")

    # Construct the final column order
    # Calls (OI, Chg OI, Volume, LTP) | StrikePrice | Puts (LTP, Volume, Chg OI, OI)
    ordered_cols = []
    
    # Call columns left side
    for col in ["Call_OpenInterest", "Call_CHG_IN_OI", "Call_Volume", "Call_LTP"]:
        if col in chain.columns:
            ordered_cols.append(col)
            
    # Center StrikePrice
    ordered_cols.append("StrikePrice")
    
    # Expiry if present
    if "Expiry" in chain.columns:
        ordered_cols.append("Expiry")
        
    # Put columns right side
    for col in ["Put_LTP", "Put_Volume", "Put_CHG_IN_OI", "Put_OpenInterest"]:
        if col in chain.columns:
            ordered_cols.append(col)

    # Select only the structured columns
    return chain.select(ordered_cols)
