PRD — MULTI-MARKET DERIVATIVES & MARKET ANALYTICS PLATFORM

Version: 1.0
Status: Product Definition
Technology: Python + Streamlit + Polars/Pandas + Plotly
Database: None
Deployment: Streamlit
Primary Data Sources: NSE initially, followed by additional Indian and international market-data providers

======================================================================
1. PRODUCT VISION
======================================================================

Build a session-based market analytics platform that allows users to
retrieve market data, analyze every available numerical field, generate
interactive visualizations, perform statistical analysis, generate
clearly labeled forecasts, and download the complete results.

The platform should support:

- Options
- Futures
- Stocks
- Indices
- Indian markets
- International markets
- Historical analysis
- Statistical forecasting
- Interactive charts
- Data export

The platform must distinguish between:

OBSERVED DATA
    Exchange/data-provider information

DERIVED ANALYTICS
    Calculations performed by the application

FORECAST
    Statistical/model-based estimates

The application must never present a prediction as guaranteed future
market data.


======================================================================
2. TECHNOLOGY STACK
======================================================================

Backend / Application:
- Python

Frontend / GUI:
- Streamlit

Data Processing:
- Polars as the primary dataframe engine
- Pandas where required by third-party libraries

Visualization:
- Plotly

Storage:
- No persistent database

Deployment:
- Streamlit deployment

Caching:
- Streamlit caching/session mechanisms

No Flask is required for the initial version.


======================================================================
3. CORE PRODUCT PRINCIPLES
======================================================================

1. Data first
   Users must be able to inspect the underlying numerical data.

2. Source transparency
   Every result should identify the source, retrieval time, market,
   instrument and date range.

3. No fabricated fields
   If a selected source does not provide a field, the application must
   display that the field is unavailable rather than creating false data.

4. Session-only data
   No permanent user dataset should be maintained by the application.

5. Provider abstraction
   The application must not be tightly coupled to NSE so additional
   markets/providers can be added later.

6. Forecasts must be labeled as estimates.


======================================================================
4. APPLICATION STRUCTURE
======================================================================

HOME

MARKET DATA
    - Options
    - Futures
    - Stocks
    - Indices

ANALYTICS
    - Option Chain
    - Open Interest
    - Volume
    - Volatility
    - Technical Analysis
    - Cross-Market Analysis

FORECAST
    - Monthly Forecast
    - Expected Range
    - Monte Carlo Simulation
    - Historical Probability
    - Backtesting

DOWNLOAD
    - Current Session Data
    - Generated Charts
    - Complete Analysis Package


======================================================================
5. OPTIONS ANALYTICS
======================================================================

Primary MVP module.

User workflow:

Select Market
    ↓
Select Exchange
    ↓
Select Underlying
    ↓
Select Expiry
    ↓
Select Strike
    ↓
Select CE / PE / Both
    ↓
Select Date / Date Range
    ↓
Fetch Data
    ↓
Analyze
    ↓
Visualize
    ↓
Download


======================================================================
6. OPTIONS DATA FIELDS
======================================================================

The application must expose every field actually returned by the
selected NSE/data-provider endpoint.

Potential fields include:

CONTRACT INFORMATION
- Market
- Exchange
- Symbol
- Underlying
- Instrument type
- Option type
- Strike price
- Expiry
- Trading date

PRICE INFORMATION
- Open
- High
- Low
- Close
- LTP
- Previous close
- Absolute change
- Percentage change

TRADING INFORMATION
- Volume
- Turnover
- Number of trades, where available

OPEN INTEREST
- Open interest
- Change in open interest
- OI percentage change

ORDER BOOK
- Bid price
- Bid quantity
- Ask price
- Ask quantity

VOLATILITY / GREEKS
- Implied volatility
- Delta
- Gamma
- Theta
- Vega
- Rho

The application must not assume that every source provides every field.
The actual provider response schema is the source of truth.


======================================================================
7. OPTION CHAIN
======================================================================

Provide a complete option-chain view wherever the selected data source
supports it.

The user should be able to switch the displayed metric:

- Open Interest
- Change in Open Interest
- Volume
- LTP
- IV
- Bid
- Ask

The chain should support:

- CE vs PE comparison
- Strike filtering
- Expiry filtering
- ITM/ATM/OTM classification
- Sorting
- Search
- Metric selection


======================================================================
8. VISUALIZATION ENGINE
======================================================================

Minimum requirement: 5 chart types.

Target: 10+ visualization modes.

Required:

1. Candlestick Chart
   For OHLC price data.

2. Line Chart
   For LTP, OI, IV, volume, change in OI and other time-series fields.

3. Bar Chart
   For volume, OI, change in OI and strike distributions.

4. Scatter Plot
   For relationships such as:
   - Price vs OI
   - Volume vs OI
   - IV vs Price

5. Heatmap
   For:
   - Strike vs date
   - Strike vs time
   - OI
   - Volume
   - IV
   - Change in OI

Additional charts:

6. Area Chart

7. Call vs Put Comparison

8. OI Distribution

9. IV Smile

10. IV Skew

11. Volume/OI Ratio

12. Price/OI Divergence


======================================================================
9. DYNAMIC GRAPH SYSTEM
======================================================================

The user must not be restricted to predefined graphs.

Example:

FIELD:
    Open Interest

X AXIS:
    Date

Y AXIS:
    Open Interest

CHART:
    Line

OR:

FIELD:
    Volume

X AXIS:
    Strike

Y AXIS:
    Volume

CHART:
    Bar


The visualization system should dynamically generate graphs based on
the selected numerical fields and compatible chart types.


======================================================================
10. FUTURES ANALYTICS
======================================================================

User workflow:

Select Market
    ↓
Select Exchange
    ↓
Select Underlying
    ↓
Select Futures Contract
    ↓
Select Expiry
    ↓
Select Date Range
    ↓
Fetch Data


Potential futures fields:

- Open
- High
- Low
- Close
- LTP
- Volume
- Turnover
- Open Interest
- Change in OI
- Percentage change
- Expiry
- Contract size
- Basis
- Other provider-specific fields


Futures analytics:

- Historical volatility
- Daily movement
- Maximum daily movement
- OI buildup
- OI unwinding
- Price/OI relationship
- Basis
- Contango
- Backwardation
- Expiry comparison
- Contract rollover analysis


======================================================================
11. STOCK ANALYTICS
======================================================================

Users select:

Market
    ↓
Country
    ↓
Exchange
    ↓
Stock
    ↓
Date Range


Potential fields:

- Open
- High
- Low
- Close
- Adjusted Close
- LTP
- Volume
- Turnover
- Percentage change
- Volatility
- Market capitalization where available


Analytics:

- Returns
- Volatility
- Drawdown
- Moving averages
- ATR
- RSI
- MACD
- Historical highs/lows
- Volume analysis
- Correlation
- Performance comparison


======================================================================
12. INDEX ANALYTICS
======================================================================

Users can select indexes from Indian or international markets.

Examples of market categories:

INDIA
- NSE
- BSE

UNITED STATES
- NYSE-related indexes/data
- NASDAQ-related indexes/data

UNITED KINGDOM
- LSE-related indexes/data

JAPAN
- TSE-related indexes/data

OTHER INTERNATIONAL MARKETS
- Added through supported data providers


International market support must depend on the availability and
permitted use of the selected data provider.


======================================================================
13. UNIVERSAL MARKET SEARCH
======================================================================

Provide one unified search interface.

Example:

Market:
    India

Exchange:
    NSE

Asset Type:
    Index

Instrument:
    NIFTY 50

Date:
    01-Aug-2026 → 29-Aug-2026

[FETCH DATA]


For international markets:

Market:
    United States

Asset:
    Index

Instrument:
    S&P 500

Date:
    Selected range

[FETCH DATA]


======================================================================
14. PROVIDER ARCHITECTURE
======================================================================

The application must use a provider abstraction layer.

Example:

providers/

    nse.py
    bse.py
    international_provider.py
    broker_provider.py


Common interface:

provider.get_instruments()
provider.get_historical_data()
provider.get_option_chain()
provider.get_futures_data()
provider.get_stock_data()
provider.get_index_data()


The rest of the application must interact with the provider interface
rather than directly calling NSE-specific functions everywhere.


======================================================================
15. HISTORICAL DATA ENGINE
======================================================================

Data flow:

USER QUERY
    ↓
DATA PROVIDER
    ↓
RAW RESPONSE
    ↓
NORMALIZER
    ↓
POLARS DATAFRAME
    ↓
FIELD REGISTRY
    ↓
ANALYTICS ENGINE
    ↓
PLOTLY
    ↓
STREAMLIT


The raw response should be retained in session memory when practical so
the user can inspect the original available fields.


======================================================================
16. FORECASTING MODULE
======================================================================

The forecasting module allows users to select an Indian or international
market, stock, index, futures contract or other supported instrument and
calculate statistical expectations for a future period.

The module must be explicitly labeled:

STATISTICAL FORECAST

It must never imply certainty.


======================================================================
17. FORECAST INPUT
======================================================================

Example:

Market:
    India

Asset Type:
    Index

Instrument:
    NIFTY 50

Historical Period:
    3 Years

Forecast Horizon:
    1 Month

Features:

[✓] Historical Price
[✓] Volume
[✓] Open Interest
[✓] Change in OI
[✓] Volatility
[✓] ATR
[✓] Moving Average
[✓] RSI
[✓] MACD
[✓] Futures Basis
[✓] Options OI
[✓] Put/Call Ratio


Features unavailable for the selected asset/source must automatically
be disabled.


======================================================================
18. FORECAST OUTPUT
======================================================================

The system may calculate:

- Expected High
- Expected Low
- Expected Midpoint
- Expected Return
- Expected Range
- Historical Volatility
- Expected Volatility
- Probability ranges
- Historical percentile ranges
- Maximum expected movement
- Expected drawdown
- Upside scenario
- Downside scenario


Example:

NIFTY 50

Current Price:
₹25,480

Model Estimated High:
₹26,410

Model Estimated Low:
₹24,870

Model Estimated Midpoint:
₹25,620

Estimated Return:
+0.55%

Historical Volatility:
14.8%

68% Model Range:
₹25,050 — ₹26,170

95% Model Range:
₹24,620 — ₹26,720


All values must be clearly marked as model/statistical estimates.


======================================================================
19. FORECAST MODELS
======================================================================

VERSION 1

Use robust statistical methods:

- Historical mean return
- Historical volatility
- Rolling volatility
- Standard deviation
- ATR
- Percentile analysis
- Historical maximum/minimum
- Moving averages


VERSION 2

Add:

- Monte Carlo simulation
- ARIMA/SARIMA
- Exponential smoothing
- GARCH


VERSION 3

Potentially add:

- Random Forest
- Gradient Boosting
- LSTM
- Transformer-based models


Machine-learning models must only be considered superior if their
out-of-sample backtesting demonstrates improvement over appropriate
baselines.


======================================================================
20. FORECAST VISUALIZATIONS
======================================================================

Required:

1. Historical Price + Forecast Range
2. Historical Volatility
3. Expected High/Low
4. Probability Distribution
5. Monte Carlo Paths
6. Drawdown
7. Historical Percentile Range


======================================================================
21. CROSS-MARKET ANALYSIS
======================================================================

Allow users to select multiple instruments.

Example:

- NIFTY
- BANK NIFTY
- S&P 500
- NASDAQ 100
- DOW
- FTSE 100
- Nikkei 225


Compare:

- Returns
- Volatility
- Drawdown
- Monthly High
- Monthly Low
- Volume
- Correlation
- Relative performance


======================================================================
22. SESSION-ONLY DATA
======================================================================

No permanent database.

Lifecycle:

USER OPENS APPLICATION
    ↓
STREAMLIT SESSION CREATED
    ↓
USER FETCHES DATA
    ↓
DATA STORED IN SESSION MEMORY
    ↓
ANALYSIS PERFORMED
    ↓
CHARTS GENERATED
    ↓
USER DOWNLOADS RESULTS
    ↓
SESSION ENDS
    ↓
DATA IS ELIGIBLE FOR CLEANUP


The application must not intentionally retain user datasets after the
session lifecycle.


======================================================================
23. CACHING
======================================================================

Use Streamlit caching to prevent unnecessary repeated requests.

Cache candidates:

- Instrument lists
- Historical data
- Static reference data
- Expensive calculations
- Derived analytics


Caching must respect data freshness and must not cause stale market data
to be presented as current.


======================================================================
24. DOWNLOAD SYSTEM
======================================================================

The user must be able to download:

RAW DATA
- CSV
- XLSX

PROCESSED DATA
- CSV
- XLSX

CHARTS
- PNG
- SVG
- HTML

COMPLETE ANALYSIS
- ZIP


Example ZIP:

NIFTY_25000_CE_03SEP2026/

    raw_data.csv
    processed_data.csv
    summary.json
    price_chart.html
    oi_chart.html
    volume_chart.html
    iv_chart.html
    heatmap.html
    analysis_summary.txt


======================================================================
25. DATA SOURCE INFORMATION
======================================================================

Every result should display:

- Data provider
- Exchange
- Market
- Instrument
- Data type
- Date range
- Retrieval timestamp
- Fields received


Example:

Source:
NSE

Instrument:
NIFTY 25000 CE

Expiry:
03-Sep-2026

Data range:
01-Aug-2026 → 29-Aug-2026

Retrieved:
29-Aug-2026 18:32 IST


======================================================================
26. ERROR HANDLING
======================================================================

The application must handle:

1. Provider unavailable
2. Invalid instrument
3. Invalid date range
4. Empty response
5. Missing fields
6. Rate limiting
7. Malformed provider response
8. Network timeout
9. Unsupported market
10. Unsupported data type


Never silently display an empty graph when the underlying data request
failed.


======================================================================
27. SECURITY
======================================================================

- API credentials must never be exposed in frontend code.
- Credentials must use Streamlit secrets/environment variables.
- User inputs must be validated.
- Arbitrary URL fetching must not be allowed.
- Provider rate limits must be respected.
- Provider authentication must remain server-side.


======================================================================
28. LEGAL / DATA POLICY
======================================================================

The application must respect the terms of each exchange and data
provider.

The product must distinguish:

EXCHANGE DATA
    Data obtained from the provider.

DERIVED ANALYTICS
    Calculations performed by the application.

FORECAST
    Model-generated statistical estimate.


The application must not claim:

"NIFTY WILL REACH ₹27,000."


It should say:

"Model-estimated range: ₹25,800–₹27,000."


Before public/commercial deployment, the data redistribution,
commercial-use and API terms of each exchange/provider must be reviewed.


======================================================================
29. MVP — PHASE 1
======================================================================

FOCUS:
NSE OPTIONS


Capabilities:

- NSE option historical data retrieval
- Date filtering
- Expiry filtering
- Strike filtering
- CE/PE filtering
- Raw data display
- All source-provided fields
- OI analysis
- Volume analysis
- Price analysis
- IV where available
- 7+ chart types
- CSV download
- Excel download
- Chart download
- HTML chart download


======================================================================
30. PHASE 2
======================================================================

NSE FUTURES

Add:

- Futures historical data
- OI
- Volume
- Basis
- Contango/backwardation
- Expiry comparison
- Rollover analysis


======================================================================
31. PHASE 3
======================================================================

STOCKS + INDICES

Add:

- Indian stocks
- Indian indices
- Universal search
- Cross-market comparison
- Technical indicators


======================================================================
32. PHASE 4
======================================================================

FORECASTING

Add:

- Monthly expected high/low
- Expected range
- Volatility forecasting
- Historical probability
- Monte Carlo simulation
- Backtesting
- Forecast visualization


======================================================================
33. PHASE 5
======================================================================

INTERNATIONAL MARKETS

Add supported international markets through legally and technically
appropriate data providers.

Provider architecture must allow new markets to be added without
rewriting the core analytics engine.


======================================================================
34. SUCCESS CRITERIA
======================================================================

The MVP is successful when a user can:

1. Select an NSE option.
2. Retrieve historical data.
3. View every field provided by the selected source.
4. Filter the dataset.
5. Generate at least 5 different chart types.
6. Analyze Call/Put data.
7. Analyze Open Interest.
8. Analyze Change in OI.
9. Analyze volume.
10. Analyze price movement.
11. Analyze IV where available.
12. Download raw data.
13. Download processed data.
14. Download generated charts.
15. Perform the workflow without creating an account.
16. Use the application without the platform maintaining a permanent
    database.
17. Select stocks/indexes/futures in later phases.
18. Generate clearly labeled statistical forecasts.
19. Compare Indian and international instruments when supported.
20. Export the complete analysis.


======================================================================
35. PRODUCT DIFFERENTIATOR
======================================================================

The product should NOT position itself as:

"A prettier NSE option-chain website."


The intended product positioning is:

"A market-data analysis workstation that lets traders retrieve
available exchange data, inspect every numerical field, transform the
data into interactive analytics, compare markets, and generate
statistically derived expectations without requiring Excel or a
separate quantitative-analysis environment."


======================================================================
36. FINAL ARCHITECTURE
======================================================================

                         USER
                           │
                           ▼
                     STREAMLIT UI
                           │
                           ▼
                 MARKET SEARCH / INPUT
                           │
                           ▼
                  DATA PROVIDER LAYER
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
         NSE               BSE        INTERNATIONAL
          │                │                │
          └────────────────┼────────────────┘
                           ▼
                    RAW MARKET DATA
                           │
                           ▼
                     NORMALIZER
                           │
                           ▼
                    POLARS / PANDAS
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
       ANALYTICS ENGINE          FORECAST ENGINE
              │                         │
              └────────────┬────────────┘
                           ▼
                         PLOTLY
                           │
                           ▼
                    STREAMLIT DASHBOARD
                           │
                 ┌─────────┴─────────┐
                 ▼                   ▼
             VISUALIZE            DOWNLOAD
                 │                   │
                 └─────────┬─────────┘
                           ▼
                    SESSION CLEANUP

NO PERSISTENT DATABASE
NO PERMANENT USER DATA
NO UNNECESSARY FLASK LAYER