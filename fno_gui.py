import streamlit as st
import pandas as pd
import datetime
import io
import time

# Import core backend functions
from fno_tracker import get_fo_tickers, calculate_extremes

# 1. Page Configuration and Theme
st.set_page_config(
    page_title="F&O Extremes Tracker Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 2. Premium Custom CSS (Glassmorphism, harmonies HSL palette, dark theme enhancements, hover effects)
st.markdown("""
<style>
    /* Google Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Outfit:wght@400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    /* Outlined header styling */
    h1, h2, h3, .main-title {
        font-family: 'Outfit', sans-serif;
        font-weight: 700;
        letter-spacing: -0.02em;
    }
    
    .main-title {
        font-size: 2.8rem;
        background: linear-gradient(135deg, #6366f1 0%, #a855f7 50%, #ec4899 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
        font-weight: 800;
    }
    
    .subtitle {
        font-size: 1.1rem;
        color: #94a3b8;
        margin-bottom: 2rem;
        font-weight: 400;
    }

    /* Glassmorphic Metric Cards */
    .metric-container {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 1.25rem;
        margin-bottom: 2rem;
    }
    
    .metric-card {
        background: rgba(30, 41, 59, 0.45);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 16px;
        padding: 1.5rem;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        position: relative;
        overflow: hidden;
    }
    
    .metric-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: linear-gradient(135deg, rgba(99, 102, 241, 0.08) 0%, rgba(236, 72, 153, 0.08) 100%);
        opacity: 0;
        transition: opacity 0.3s ease;
        z-index: 0;
    }
    
    .metric-card:hover {
        transform: translateY(-4px);
        border-color: rgba(99, 102, 241, 0.3);
        box-shadow: 0 12px 20px -8px rgba(99, 102, 241, 0.25);
    }
    
    .metric-card:hover::before {
        opacity: 1;
    }
    
    .metric-card-title {
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94a3b8;
        margin-bottom: 0.5rem;
        font-weight: 600;
        position: relative;
        z-index: 1;
    }
    
    .metric-card-value {
        font-size: 2rem;
        font-weight: 700;
        color: #f8fafc;
        line-height: 1;
        margin-bottom: 0.4rem;
        position: relative;
        z-index: 1;
        font-family: 'Outfit', sans-serif;
    }
    
    .metric-card-desc {
        font-size: 0.8rem;
        color: #64748b;
        position: relative;
        z-index: 1;
    }
    
    .metric-bullet-bullish {
        color: #10b981;
    }
    
    .metric-bullet-bearish {
        color: #ef4444;
    }

    /* Style the sidebar */
    section[data-testid="stSidebar"] {
        background-color: #0f172a !important;
        border-right: 1px solid rgba(255, 255, 255, 0.06);
    }
    
    section[data-testid="stSidebar"] .stButton button {
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%) !important;
        color: white !important;
        border: none !important;
        font-weight: 600 !important;
        border-radius: 8px !important;
        transition: all 0.2s ease !important;
        width: 100%;
        padding: 0.6rem 1rem !important;
    }
    
    section[data-testid="stSidebar"] .stButton button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(99, 102, 241, 0.4);
    }
    
    /* Code log simulator block */
    .log-box {
        background-color: #020617;
        font-family: 'Courier New', Courier, monospace;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 1rem;
        color: #38bdf8;
        font-size: 0.85rem;
        max-height: 200px;
        overflow-y: auto;
        margin-bottom: 1.5rem;
    }

    /* Table custom cell elements */
    .badge {
        padding: 0.2rem 0.5rem;
        border-radius: 6px;
        font-size: 0.75rem;
        font-weight: 600;
        display: inline-block;
    }
    .badge-bull {
        background-color: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.3);
    }
    .badge-bear {
        background-color: rgba(239, 68, 68, 0.15);
        color: #f87171;
        border: 1px solid rgba(239, 68, 68, 0.3);
    }
    .badge-neutral {
        background-color: rgba(100, 116, 139, 0.15);
        color: #cbd5e1;
        border: 1px solid rgba(100, 116, 139, 0.3);
    }
</style>
""", unsafe_allow_html=True)

# 3. Session State Initialization (prevents UI flashing & losing data on filter selection)
if 'result_df' not in st.session_state:
    st.session_state.result_df = None
if 'month_label' not in st.session_state:
    st.session_state.month_label = ""
if 'execution_logs' not in st.session_state:
    st.session_state.execution_logs = []
if 'f&o_stocks' not in st.session_state:
    with st.spinner("Fetching active F&O underlying stock list..."):
        try:
            st.session_state['f&o_stocks'] = get_fo_tickers()
        except Exception:
            st.session_state['f&o_stocks'] = ["RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "BHARTIARTL", "ITC", "LT", "HINDUNILVR", "AXISBANK", "TATAMOTORS", "SUNPHARMA", "MARUTI", "KOTAKBANK", "COALINDIA", "POWERGRID", "JSWSTEEL", "TITAN", "ULTRACEMCO", "HCLTECH", "M&M", "WIPRO", "ADANIPORTS", "BPCL", "BAJFINANCE", "BAJAJFINSV", "NESTLEIND", "DRREDDY", "CIPLA", "BEL", "HAL"]

# Helper to check if plotly is installed
try:
    import plotly.express as px
    import plotly.graph_objects as go
    plotly_available = True
except ImportError:
    plotly_available = False

# 4. Sidebar Configuration
st.sidebar.markdown("<h2 style='font-family:Outfit,sans-serif;color:#f8fafc;margin-bottom:1.5rem;'>⚙️ Configuration</h2>", unsafe_allow_html=True)

# Data source selection
source_choice = st.sidebar.radio(
    "Data Source",
    options=["yfinance", "tradingview"],
    index=0,
    help="Yahoo Finance is fast and doesn't require extra setups. TradingView uses historical bars (may require tvdatafeed package)."
)

# Date constraints
today = datetime.date.today()
current_month_check = st.sidebar.checkbox("Track Current Month-to-Date", value=False)

if current_month_check:
    start_date = today.replace(day=1)
    end_date = today
    month_val = start_date.month
    year_val = start_date.year
    st.sidebar.info(f"Targeting: {start_date.strftime('%B %Y')} (MTD)")
else:
    # Build dynamic years & months selectors
    years = list(range(today.year - 4, today.year + 2))
    year_val = st.sidebar.selectbox("Target Year", options=years, index=years.index(today.year))
    
    months = [
        ("January", 1), ("February", 2), ("March", 3), ("April", 4),
        ("May", 5), ("June", 6), ("July", 7), ("August", 8),
        ("September", 9), ("October", 10), ("November", 11), ("December", 12)
    ]
    
    # Default to last month
    last_month_date = today.replace(day=1) - datetime.timedelta(days=1)
    default_month_idx = last_month_date.month - 1
    
    month_name, month_val = st.sidebar.selectbox(
        "Target Month",
        options=months,
        format_func=lambda x: x[0],
        index=default_month_idx
    )
    
    # Calculate start and end date
    start_date = datetime.date(year_val, month_val, 1)
    if month_val == 12:
        end_date = datetime.date(year_val + 1, 1, 1) - datetime.timedelta(days=1)
    else:
        end_date = datetime.date(year_val, month_val + 1, 1) - datetime.timedelta(days=1)
        
    # Cap end date if in future
    if end_date > today:
        end_date = today

# Stock list options
st.sidebar.markdown("---")
stock_selection_mode = st.sidebar.radio(
    "Stocks Selection",
    options=["All Active F&O Underlying Stocks", "Custom Tickers List"],
    index=0
)

all_stocks = st.session_state['f&o_stocks']
selected_symbols = all_stocks

if stock_selection_mode == "Custom Tickers List":
    selected_symbols = st.sidebar.multiselect(
        "Select Tickers",
        options=all_stocks,
        default=all_stocks[:5]  # Default to top 5 for quick demo
    )
    
    if not selected_symbols:
        st.sidebar.error("⚠️ Please select at least one ticker.")

# Run analytics triggers
st.sidebar.markdown("<br>", unsafe_allow_html=True)
run_trigger = st.sidebar.button("🚀 Run Analytics Engine", disabled=(len(selected_symbols) == 0))

# 5. Header Section
st.markdown("<div class='main-title'>📈 F&O Extremes Tracker</div>", unsafe_allow_html=True)
st.markdown("<div class='subtitle'>Analyze High and Low pricing distribution, extremes sequence, and duration metrics for NSE F&O stocks.</div>", unsafe_allow_html=True)

# 6. Main Dashboard Engine Execution
if run_trigger:
    st.session_state.execution_logs = []
    
    # Create interactive progress bar
    progress_container = st.empty()
    status_text = st.empty()
    
    # Log simulator expander
    log_expander = st.expander("🛠️ Real-time Processing Console Log", expanded=True)
    log_output = log_expander.empty()
    
    def gui_progress_callback(current, total, message):
        # Update progress bar
        if total > 0:
            progress_percent = min(1.0, current / total)
            progress_container.progress(progress_percent)
        
        # Format status message
        status_text.markdown(f"**Status:** {message} ({current}/{total})")
        
        # Add to logs state
        log_line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {message}"
        st.session_state.execution_logs.append(log_line)
        
        # Display logs in scrollable console
        console_content = "<div class='log-box'>" + "<br>".join(st.session_state.execution_logs[-6:]) + "</div>"
        log_output.markdown(console_content, unsafe_allow_html=True)

    try:
        # Run calculation
        result_df = calculate_extremes(
            start_date=start_date,
            end_date=end_date,
            symbols=selected_symbols,
            source=source_choice,
            progress_callback=gui_progress_callback
        )
        
        # Clean progress bars on success
        progress_container.empty()
        status_text.empty()
        
        # Save results in Session State
        st.session_state.result_df = result_df
        st.session_state.month_label = start_date.strftime("%B %Y")
        st.success(f"🎉 Successfully completed calculations for {len(result_df)} stocks in {st.session_state.month_label}!")
        time.sleep(1)
        st.rerun()
        
    except Exception as e:
        progress_container.empty()
        status_text.empty()
        st.error(f"❌ Execution failed: {e}")
        st.session_state.execution_logs.append(f"[ERROR] {str(e)}")
        console_content = "<div class='log-box' style='color:#ef4444; border-color:#ef4444;'>" + "<br>".join(st.session_state.execution_logs[-6:]) + "</div>"
        log_output.markdown(console_content, unsafe_allow_html=True)

# 7. Render Dashboard Results
if st.session_state.result_df is not None:
    df = st.session_state.result_df
    
    # Calculate KPI Stats
    total_processed = len(df)
    bullish_df = df[df["Sequence"] == "Low occurred before High"]
    bearish_df = df[df["Sequence"] == "High occurred before Low"]
    neutral_df = df[df["Sequence"] == "High & Low on same day"]
    
    bullish_count = len(bullish_df)
    bearish_count = len(bearish_df)
    neutral_count = len(neutral_df)
    
    bullish_pct = (bullish_count / total_processed * 100) if total_processed > 0 else 0
    bearish_pct = (bearish_count / total_processed * 100) if total_processed > 0 else 0
    
    avg_trading_days = df["Trading Days Between"].mean()
    avg_calendar_days = df["Calendar Days Between"].mean()
    
    # Display Gorgeous KPI Cards
    st.markdown(f"""
    <div class='metric-container'>
        <div class='metric-card'>
            <div class='metric-card-title'>📅 Target Period</div>
            <div class='metric-card-value'>{st.session_state.month_label}</div>
            <div class='metric-card-desc'>{start_date.strftime('%d-%b-%Y')} to {end_date.strftime('%d-%b-%Y')}</div>
        </div>
        <div class='metric-card'>
            <div class='metric-card-title'>📊 Underlyings Processed</div>
            <div class='metric-card-value'>{total_processed}</div>
            <div class='metric-card-desc'>Active F&O Stocks tracked</div>
        </div>
        <div class='metric-card'>
            <div class='metric-card-title'>🟢 Bullish Structure</div>
            <div class='metric-card-value'>{bullish_count} <span style='font-size:1.1rem;color:#34d399;'>({bullish_pct:.1f}%)</span></div>
            <div class='metric-card-desc'><span class='metric-bullet-bullish'>●</span> Low occurred before High</div>
        </div>
        <div class='metric-card'>
            <div class='metric-card-title'>🔴 Bearish Structure</div>
            <div class='metric-card-value'>{bearish_count} <span style='font-size:1.1rem;color:#f87171;'>({bearish_pct:.1f}%)</span></div>
            <div class='metric-card-desc'><span class='metric-bullet-bearish'>●</span> High occurred before Low</div>
        </div>
        <div class='metric-card'>
            <div class='metric-card-title'>🕒 Avg Trading Duration</div>
            <div class='metric-card-value'>{avg_trading_days:.1f} Days</div>
            <div class='metric-card-desc'>Between extremes (~{avg_calendar_days:.1f} Cal. Days)</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Setup tabs
    tab_dashboard, tab_raw_table, tab_exporter, tab_guide = st.tabs([
        "📊 Visual Dashboard & Market Trends",
        "📋 Interactive Extremes Table",
        "💾 File Exporter Center",
        "📘 User Guide"
    ])
    
    # ------------------ TAB 1: VISUAL DASHBOARD ------------------
    with tab_dashboard:
        if plotly_available:
            col_left, col_right = st.columns(2)
            
            with col_left:
                st.markdown("<h3 style='font-size:1.3rem; margin-bottom:1rem;'>🎯 Market Bias / Trend Distribution</h3>", unsafe_allow_html=True)
                labels = ['Bullish (Low -> High)', 'Bearish (High -> Low)', 'Neutral (Same Day)']
                values = [bullish_count, bearish_count, neutral_count]
                colors = ['#10b981', '#ef4444', '#64748b']
                
                fig_pie = go.Figure(data=[go.Pie(
                    labels=labels,
                    values=values,
                    hole=.4,
                    marker=dict(colors=colors, line=dict(color='#0f172a', width=2))
                )])
                fig_pie.update_layout(
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#cbd5e1'),
                    legend=dict(orientation="h", yanchor="bottom", y=-0.1, xanchor="center", x=0.5),
                    margin=dict(t=10, b=40, l=10, r=10),
                    height=350
                )
                st.plotly_chart(fig_pie, use_container_width=True)
                
            with col_right:
                st.markdown("<h3 style='font-size:1.3rem; margin-bottom:1rem;'>⏳ Trading Days Between Extremes Distribution</h3>", unsafe_allow_html=True)
                
                fig_hist = px.histogram(
                    df,
                    x="Trading Days Between",
                    nbins=min(15, len(df)),
                    color_discrete_sequence=['#8b5cf6'],
                    labels={"Trading Days Between": "Trading Days", "count": "Frequency"}
                )
                fig_hist.update_layout(
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(30, 41, 59, 0.2)',
                    font=dict(color='#cbd5e1'),
                    xaxis=dict(showgrid=False, title_font=dict(size=12)),
                    yaxis=dict(gridcolor='rgba(255,255,255,0.06)', title_font=dict(size=12)),
                    margin=dict(t=10, b=10, l=10, r=10),
                    height=350
                )
                st.plotly_chart(fig_hist, use_container_width=True)
                
            st.markdown("---")
            st.markdown("<h3 style='font-size:1.3rem; margin-bottom:1rem;'>📅 Timeline Clustering (Date Distribution of Extremes)</h3>", unsafe_allow_html=True)
            st.markdown("<div style='font-size:0.85rem; color:#94a3b8; margin-bottom:1.5rem;'>This chart analyzes when highs and lows occurred across the month. Clusters of lows often indicate selling exhaustion (market bottoms), while clusters of highs signify peak momentum.</div>", unsafe_allow_html=True)
            
            # Prepare timeline df
            timeline_data = []
            for _, row in df.iterrows():
                timeline_data.append({"Ticker": row["Ticker"], "Date": row["High Date"], "Type": "Monthly High", "Price": row["Monthly High Price (₹)"]})
                timeline_data.append({"Ticker": row["Ticker"], "Date": row["Low Date"], "Type": "Monthly Low", "Price": row["Monthly Low Price (₹)"]})
            
            df_timeline = pd.DataFrame(timeline_data)
            df_timeline["Date"] = pd.to_datetime(df_timeline["Date"])
            
            # Count events per day
            df_timeline_agg = df_timeline.groupby(["Date", "Type"]).size().reset_index(name="Occurrences")
            
            fig_timeline = px.bar(
                df_timeline_agg,
                x="Date",
                y="Occurrences",
                color="Type",
                barmode="group",
                color_discrete_map={"Monthly High": "#ec4899", "Monthly Low": "#3b82f6"},
                labels={"Occurrences": "Number of Stocks reaching Extreme"}
            )
            fig_timeline.update_layout(
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(30, 41, 59, 0.2)',
                font=dict(color='#cbd5e1'),
                xaxis=dict(showgrid=False, tickformat="%b %d", title="Calendar Date"),
                yaxis=dict(gridcolor='rgba(255,255,255,0.06)', title="Count of Underlyings"),
                margin=dict(t=10, b=10, l=10, r=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                height=380
            )
            st.plotly_chart(fig_timeline, use_container_width=True)
            
            # Bottom table for quick extreme standouts
            st.markdown("---")
            col_ext_left, col_ext_right = st.columns(2)
            with col_ext_left:
                st.markdown("<h4 style='color:#34d399;font-weight:600;'>🟢 Top Bullish Speedrunners (Shortest Days, Low to High)</h4>", unsafe_allow_html=True)
                bull_speed = bullish_df.sort_values(by="Trading Days Between").head(5)[["Ticker", "Trading Days Between", "Monthly Low Price (₹)", "Monthly High Price (₹)"]]
                st.dataframe(bull_speed, hide_index=True, use_container_width=True)
                
            with col_ext_right:
                st.markdown("<h4 style='color:#f87171;font-weight:600;'>🔴 Top Bearish Speedrunners (Shortest Days, High to Low)</h4>", unsafe_allow_html=True)
                bear_speed = bearish_df.sort_values(by="Trading Days Between").head(5)[["Ticker", "Trading Days Between", "Monthly High Price (₹)", "Monthly Low Price (₹)"]]
                st.dataframe(bear_speed, hide_index=True, use_container_width=True)
                
        else:
            st.warning("⚠️ Plotly is not installed. Visual graphs cannot be rendered. Install with `pip install plotly` for interactive charts.")
            
    # ------------------ TAB 2: RAW DATA TABLE ------------------
    with tab_raw_table:
        st.markdown("<h3 style='font-size:1.3rem; margin-bottom:0.5rem;'>📋 Filterable & Searchable Extremes Record Sheet</h3>", unsafe_allow_html=True)
        st.markdown("<div style='font-size:0.85rem; color:#94a3b8; margin-bottom:1.5rem;'>Click column headers to sort. Double click values to select. Use the table search bar to filter instantly by ticker symbol or date.</div>", unsafe_allow_html=True)
        
        # Search filter
        search_query = st.text_input("🔍 Quick Search Ticker", placeholder="Enter ticker symbol (e.g. RELIANCE)...").upper().strip()
        
        # Filters row
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            seq_filter = st.selectbox("Filter by Sequence Structure", options=["All", "Bullish (Low -> High)", "Bearish (High -> Low)", "Neutral (Same Day)"])
        with col_f2:
            max_trading_days = st.slider("Filter Max Trading Days Between", min_value=0, max_value=int(df["Trading Days Between"].max()), value=int(df["Trading Days Between"].max()))
        with col_f3:
            price_sort = st.selectbox("Sorted By", options=["None", "Highest Price High", "Lowest Price Low", "Longest Day Span", "Shortest Day Span"])

        # Apply Filters
        filtered_df = df.copy()
        if search_query:
            filtered_df = filtered_df[filtered_df["Ticker"].str.contains(search_query)]
            
        if seq_filter == "Bullish (Low -> High)":
            filtered_df = filtered_df[filtered_df["Sequence"] == "Low occurred before High"]
        elif seq_filter == "Bearish (High -> Low)":
            filtered_df = filtered_df[filtered_df["Sequence"] == "High occurred before Low"]
        elif seq_filter == "Neutral (Same Day)":
            filtered_df = filtered_df[filtered_df["Sequence"] == "High & Low on same day"]
            
        filtered_df = filtered_df[filtered_df["Trading Days Between"] <= max_trading_days]
        
        if price_sort == "Highest Price High":
            filtered_df = filtered_df.sort_values(by="Monthly High Price (₹)", ascending=False)
        elif price_sort == "Lowest Price Low":
            filtered_df = filtered_df.sort_values(by="Monthly Low Price (₹)", ascending=True)
        elif price_sort == "Longest Day Span":
            filtered_df = filtered_df.sort_values(by="Trading Days Between", ascending=False)
        elif price_sort == "Shortest Day Span":
            filtered_df = filtered_df.sort_values(by="Trading Days Between", ascending=True)

        # Style sequence column dynamically
        def style_sequence(val):
            if val == "Low occurred before High":
                return 'color: #34d399; font-weight: 500;'
            elif val == "High occurred before Low":
                return 'color: #f87171; font-weight: 500;'
            return 'color: #cbd5e1;'

        styled_df = filtered_df.style.map(style_sequence, subset=['Sequence']).format({
            "Monthly High Price (₹)": "₹{:,.2f}",
            "Monthly Low Price (₹)": "₹{:,.2f}"
        })

        st.dataframe(
            styled_df,
            column_config={
                "Ticker": st.column_config.TextColumn("Stock Ticker", help="NSE Underlying Symbol", width="medium"),
                "Monthly High Price (₹)": st.column_config.NumberColumn("Monthly High (₹)", format="%.2f", width="medium"),
                "High Date": st.column_config.TextColumn("High Date", width="medium"),
                "Monthly Low Price (₹)": st.column_config.NumberColumn("Monthly Low (₹)", format="%.2f", width="medium"),
                "Low Date": st.column_config.TextColumn("Low Date", width="medium"),
                "Trading Days Between": st.column_config.NumberColumn("Trading Days", width="small"),
                "Calendar Days Between": st.column_config.NumberColumn("Cal. Days", width="small"),
                "Sequence": st.column_config.TextColumn("Trend Sequence Structure", width="large")
            },
            hide_index=True,
            use_container_width=True
        )
        st.markdown(f"<div style='font-size:0.8rem;color:#64748b;text-align:right;'>Showing {len(filtered_df)} of {total_processed} items</div>", unsafe_allow_html=True)

    # ------------------ TAB 3: EXPORTER CENTER ------------------
    with tab_exporter:
        st.markdown("<h3 style='font-size:1.3rem; margin-bottom:1rem;'>💾 Download Analysis Excel & CSV Worksheets</h3>", unsafe_allow_html=True)
        st.markdown("<div style='font-size:0.85rem; color:#94a3b8; margin-bottom:2rem;'>Export your analytical dataset into fully formatted sheets. The Excel/CSV formats generated here are natively recognized by MS Excel, Google Sheets, or custom quantitative notebooks.</div>", unsafe_allow_html=True)
        
        col_csv, col_xlsx = st.columns(2)
        
        # Prepare CSV Buffer
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_bytes = csv_buffer.getvalue().encode('utf-8')
        
        # Prepare XLSX Buffer
        xlsx_buffer = io.BytesIO()
        excel_ready = False
        try:
            with pd.ExcelWriter(xlsx_buffer, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name="F&O Extremes Analysis")
            excel_ready = True
        except Exception as e:
            st.session_state.execution_logs.append(f"[WARNING] openpyxl failed: {e}")
            
        file_suffix = st.session_state.month_label.replace(" ", "_").lower()
        
        with col_csv:
            st.markdown("<div class='metric-card' style='text-align:center;'>", unsafe_allow_html=True)
            st.markdown("<h4>📄 Export CSV Format</h4>", unsafe_allow_html=True)
            st.markdown("<div style='font-size:0.8rem;color:#94a3b8;margin-bottom:1.5rem;'>Universal comma-separated format. Best compatibility for raw data import.</div>", unsafe_allow_html=True)
            st.download_button(
                label="📥 Download CSV Sheet",
                data=csv_bytes,
                file_name=f"fno_extremes_tracker_{file_suffix}_{source_choice}.csv",
                mime="text/csv",
                use_container_width=True
            )
            st.markdown("</div>", unsafe_allow_html=True)
            
        with col_xlsx:
            st.markdown("<div class='metric-card' style='text-align:center;'>", unsafe_allow_html=True)
            st.markdown("<h4>📊 Export Excel Format</h4>", unsafe_allow_html=True)
            st.markdown("<div style='font-size:0.8rem;color:#94a3b8;margin-bottom:1.5rem;'>Rich formatted workbook. Best compatibility for Microsoft Excel or reporting.</div>", unsafe_allow_html=True)
            
            if excel_ready:
                st.download_button(
                    label="📥 Download Excel Workbook",
                    data=xlsx_buffer.getvalue(),
                    file_name=f"fno_extremes_tracker_{file_suffix}_{source_choice}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
            else:
                st.info("⚠️ openpyxl is not installed. Excel Workbook export is unavailable. Please download CSV instead.")
            st.markdown("</div>", unsafe_allow_html=True)

    # ------------------ TAB 4: USER GUIDE ------------------
    with tab_guide:
        st.markdown("""
        ### 📘 Underlyings Extreme Metrics Documentation & Strategy Guide
        
        This dashboard measures the dynamic **Monthly Extremes structure** for NSE F&O stocks. Understanding the speed, dates, and order in which stocks reach their highs and lows provides valuable insight into structural swing trends.
        
        #### 📈 Extreme Sequence Meanings
        
        *   **🟢 Low occurred before High (Bullish)**:
            The stock marked its lowest price of the month *before* hitting its highest price. This indicates that buying support entered early in the month and drove prices upward toward the close.
            
        *   **🔴 High occurred before Low (Bearish)**:
            The stock marked its highest price of the month *before* falling to its lowest price. This signals that selling pressure dominated early, creating lower lows and trapping buyers who entered early in the month.
            
        *   **⚪ High & Low on same day (Neutral)**:
            The stock experienced extreme volatility on a single trading day that set both the monthly high and low (often due to news, earnings gap downs followed by major reversals, or gap ups followed by massive profit booking).
            
        #### ⏳ Understanding Trading Days vs. Calendar Days
        
        *   **Trading Days** represents the number of active market sessions (excluding weekends and official NSE holidays) between the high and low dates. This is highly useful for swing traders using Gann Cycle analysis or duration-based mean-reversion setups.
        *   **Calendar Days** represents the absolute physical calendar timeline.
        
        #### 🧭 How to use this Dashboard
        1.  Use the **Sidebar Configuration** on the left to customize your data criteria.
        2.  Select your **Data Source** (Yahoo Finance is default and runs instantly; TradingView requires websocket capabilities).
        3.  Choose your **Target Period** (either a complete custom calendar month or check the box to track the **Current Month-to-Date**).
        4.  Pick your stock list size (use the fallback Kite underlying list of 180+ stocks, or define a small custom watchlist of tickers you actively trade).
        5.  Click **🚀 Run Analytics Engine** to trigger calculations. A progress bar will track downloading and computation.
        6.  Explore computed results, visualize macro clusters on the timeline, filter specific swing speedrunners, and export clean sheets inside the interactive tabs.
        """)

else:
    # Render welcome state
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("<div class='metric-card' style='text-align:center; padding:3rem; max-width:800px; margin: 0 auto;'>", unsafe_allow_html=True)
    st.markdown("<h2 style='font-family:Outfit,sans-serif;color:#f8fafc;margin-bottom:1rem;'>📊 Ready to Track F&O Extremes</h2>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:0.95rem;color:#94a3b8;margin-bottom:2rem;'>Choose your target month, data source, and stock symbol configuration in the left sidebar, and click <b>🚀 Run Analytics Engine</b> to execute the calculations. Results will render instantly in this dashboard.</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
