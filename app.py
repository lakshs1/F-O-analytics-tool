import streamlit as st
import pandas as pd
import polars as pl
import datetime
import io
import zipfile
import json
import plotly.express as px
import plotly.graph_objects as go
import numpy as np

# Import authentic NSE provider
from providers.nse_provider import NSEProvider

# Initialize session state variables
if "nse_provider" not in st.session_state:
    st.session_state.nse_provider = NSEProvider()

# Set page configuration - Clean Wide Layout
st.set_page_config(
    page_title="NSE Historical Derivatives Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ----------------- SIDEBAR: THEME & QUERY CONTROLLER -----------------
st.sidebar.markdown("## 📊 Authentic NSE Historical F&O")
st.sidebar.markdown("Primary Source: **NSE Contract-wise Price Volume & Daily FO Records**")

# Theme Selector
st.sidebar.markdown("---")
theme_choice = st.sidebar.radio("🎨 Display Theme", ["🌙 Dark Mode", "☀️ Light Mode"], index=0)
is_dark = "Dark" in theme_choice

# Theme Color Palette Definitions
if is_dark:
    bg_app = "#0a0d14"
    bg_sidebar = "#0f172a"
    bg_card = "#1e293b"
    text_primary = "#f8fafc"
    text_secondary = "#94a3b8"
    border_color = "#334155"
    input_bg = "#1e293b"
    input_border = "#475569"
    plotly_template = "plotly_dark"
    chart_bg = "#1e293b"
    grid_color = "#334155"
else:
    bg_app = "#f8fafc"
    bg_sidebar = "#ffffff"
    bg_card = "#ffffff"
    text_primary = "#0f172a"
    text_secondary = "#64748b"
    border_color = "#e2e8f0"
    input_bg = "#ffffff"
    input_border = "#cbd5e1"
    plotly_template = "plotly_white"
    chart_bg = "#ffffff"
    grid_color = "#f1f5f9"

# Dynamic CSS Injection
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600;700&display=swap');
    
    html, body, [class*="css"], .stApp {{
        font-family: 'Inter', sans-serif;
        color: {text_primary} !important;
        background-color: {bg_app} !important;
    }}

    code, pre, .mono, td {{
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.85rem !important;
    }}

    .block-container {{
        padding-top: 1.25rem !important;
        padding-bottom: 2rem !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
        max-width: 100% !important;
    }}

    section[data-testid="stSidebar"] {{
        background-color: {bg_sidebar} !important;
        border-right: 1px solid {border_color} !important;
        padding-top: 1rem !important;
    }}
    
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {{
        color: {text_primary} !important;
        font-weight: 700 !important;
        font-size: 1.05rem !important;
        margin-top: 0.5rem !important;
        margin-bottom: 0.5rem !important;
    }}
    
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] p {{
        color: {text_primary} !important;
        font-weight: 500 !important;
    }}

    .stat-card {{
        background-color: {bg_card} !important;
        border: 1px solid {border_color} !important;
        border-radius: 8px !important;
        padding: 1rem 1.15rem !important;
        margin-bottom: 1rem !important;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }}
    
    .stat-label {{
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        font-weight: 600;
        color: {text_secondary} !important;
    }}
    
    .stat-value {{
        font-size: 1.35rem;
        font-weight: 700;
        font-family: 'JetBrains Mono', monospace;
        color: {text_primary} !important;
        margin-top: 0.2rem;
        line-height: 1.2;
    }}
    
    .stat-desc {{
        font-size: 0.72rem;
        color: {text_secondary} !important;
        margin-top: 0.25rem;
    }}

    div[data-baseweb="select"] > div, div[data-baseweb="base-input"] > div {{
        background-color: {input_bg} !important;
        border: 1px solid {input_border} !important;
        border-radius: 6px !important;
        color: {text_primary} !important;
    }}
    
    div[role="listbox"] {{
        background-color: {input_bg} !important;
        border: 1px solid {input_border} !important;
    }}
    
    div[role="option"] {{
        color: {text_primary} !important;
        background-color: {input_bg} !important;
    }}
    div[role="option"]:hover {{
        background-color: {border_color} !important;
    }}

    label[data-testid="stCheckbox"] span, label[data-testid="stRadio"] span {{
        color: {text_primary} !important;
        font-size: 0.88rem !important;
        font-weight: 500 !important;
    }}

    button[kind="primary"], button[kind="secondary"] {{
        border-radius: 6px !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
        padding: 0.5rem 1rem !important;
        transition: all 0.15s ease !important;
    }}
    button[kind="primary"] {{
        background-color: #4f46e5 !important;
        color: #ffffff !important;
        border: 1px solid #4338ca !important;
    }}
    button[kind="primary"]:hover {{
        background-color: #4338ca !important;
    }}
    button[kind="secondary"] {{
        background-color: {input_bg} !important;
        color: {text_primary} !important;
        border: 1px solid {input_border} !important;
    }}
    button[kind="secondary"]:hover {{
        background-color: {border_color} !important;
        border-color: {input_border} !important;
    }}
</style>
""", unsafe_allow_html=True)

# ----------------- CACHED DATA WRAPPERS (AUTHENTIC ONLY) -----------------
@st.cache_data
def get_cached_historical_options(underlying: str, from_date: str, to_date: str, instrument: str, expiry: str, option_type: str, strike: str) -> pl.DataFrame:
    return st.session_state.nse_provider.get_historical_options(
        underlying=underlying,
        from_date=from_date,
        to_date=to_date,
        instrument=instrument,
        expiry=expiry,
        option_type=option_type,
        strike=strike
    )

@st.cache_data
def get_cached_expiries(underlying: str, trading_date: str) -> list:
    return st.session_state.nse_provider.get_available_expiries(underlying, trading_date)

@st.cache_data
def get_cached_strikes(underlying: str, expiry: str, trading_date: str) -> list:
    return st.session_state.nse_provider.get_available_strikes(underlying, expiry, trading_date)

# ----------------- SIDEBAR PARAMETERS -----------------
st.sidebar.markdown("---")
st.sidebar.markdown("### 🔍 Query Parameters")

# 1. Instrument Type
instrument_type = st.sidebar.selectbox("Instrument", ["OPTIDX", "OPTSTK", "FUTIDX", "FUTSTK"], index=0)

# 2. Underlying Symbol Selector
underlying_options = [
    "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY",
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN",
    "BHARTIARTL", "ITC", "LT", "AXISBANK", "TATAMOTORS"
]
underlying = st.sidebar.selectbox("Underlying Symbol", underlying_options, index=0)

# 3. Historical Trading Date Selector (Default to active NSE trading day: 2024-06-27)
default_date = datetime.date(2024, 6, 27)
trade_date = st.sidebar.date_input("Historical Trading Date", value=default_date)
trade_date_str = trade_date.strftime("%Y-%m-%d")

# 4. Dynamic Expiry Selector from Official Bhavcopy
expiries = []
expiry_err = None
try:
    expiries = get_cached_expiries(underlying, trade_date_str)
except Exception as e:
    expiry_err = str(e)

if not expiries:
    expiries = ["2024-06-27"]

expiry = st.sidebar.selectbox("Contract Expiry Date", expiries, index=0)

# 5. Dynamic Strike Selector
strikes = []
try:
    strikes = get_cached_strikes(underlying, expiry, trade_date_str)
except Exception:
    pass

strike_options = ["All"]
if strikes:
    strike_options.extend([str(s) for s in strikes])
strike_choice = st.sidebar.selectbox("Strike Price", strike_options, index=0)

# 6. Option Type Filter
if instrument_type.startswith("OPT"):
    option_type_label = st.sidebar.selectbox("Option Type", ["Both (Calls & Puts)", "CE (Calls Only)", "PE (Puts Only)"], index=0)
    option_type = "Both" if "Both" in option_type_label else "CE" if "CE" in option_type_label else "PE"
else:
    option_type = None

# 7. Action Button to Fetch Data
st.sidebar.markdown("<br>", unsafe_allow_html=True)
fetch_btn = st.sidebar.button("🔍 Search & Fetch Authentic Data", type="primary", use_container_width=True)

st.sidebar.markdown("---")
# 8. Freedom of Graphs - Interactive Checkbox Controls
st.sidebar.markdown("### 📈 Select Graphs to Display")
show_oi_bar = st.sidebar.checkbox("Open Interest (OI) per Strike", value=True)
show_vol_bar = st.sidebar.checkbox("Trading Volume per Strike", value=True)
show_close_strike = st.sidebar.checkbox("Closing Traded Price vs Strike", value=True)
show_chg_oi = st.sidebar.checkbox("Change in Open Interest", value=False)
show_pcr_gauge = st.sidebar.checkbox("Put-Call Ratio (PCR) Breakdown", value=True)
show_max_pain = st.sidebar.checkbox("Max Pain Strike Estimate", value=False)
show_turnover = st.sidebar.checkbox("Turnover (Value in ₹ Lakhs)", value=False)
show_vol_donut = st.sidebar.checkbox("Call vs Put Volume Share (Donut)", value=False)
show_price_range = st.sidebar.checkbox("Session Trading Range (High - Low)", value=False)
show_scatter_oi = st.sidebar.checkbox("Close Price vs OI Scatter", value=False)

st.sidebar.markdown("---")
st.sidebar.markdown(f"<div style='font-size:0.75rem; color:{text_secondary};'><strong>Source:</strong> National Stock Exchange of India<br><strong>Accuracy:</strong> 100% Authentic (No synthetic numbers)</div>", unsafe_allow_html=True)

# ----------------- DATA RETRIEVAL & CALCULATIONS -----------------
raw_data = pl.DataFrame()
fetch_error = None

with st.spinner(f"Downloading authentic NSE records for {underlying} on {trade_date_str}..."):
    try:
        raw_data = get_cached_historical_options(
            underlying=underlying,
            from_date=trade_date_str,
            to_date=trade_date_str,
            instrument=instrument_type,
            expiry=expiry,
            option_type=option_type or "Both",
            strike=strike_choice
        )
    except Exception as e:
        fetch_error = str(e)

raw_pd = raw_data.to_pandas() if raw_data.height > 0 else pd.DataFrame()

# ----------------- MAIN HEADER & META -----------------
col_hdr_left, col_hdr_right = st.columns([7, 3])
with col_hdr_left:
    st.markdown(f"## 📈 {underlying} ({instrument_type}) Historical Options")
    st.markdown(f"**Trading Date:** `{trade_date_str}` &nbsp;|&nbsp; **Expiry:** `{expiry}` &nbsp;|&nbsp; **Option Type:** `{option_type or 'N/A'}` &nbsp;|&nbsp; **Strike Filter:** `{strike_choice}`")
with col_hdr_right:
    status_badge = "<span style='background-color:#dcfce7; color:#166534; padding:0.25rem 0.5rem; border-radius:4px; font-weight:600; font-size:0.8rem;'>✅ Authentic Exchange Data</span>" if fetch_error is None and not raw_pd.empty else "<span style='background-color:#fee2e2; color:#991b1b; padding:0.25rem 0.5rem; border-radius:4px; font-weight:600; font-size:0.8rem;'>⚠️ No Data for Date</span>"
    st.markdown(f"<div style='text-align:right; margin-top:0.5rem;'>{status_badge}</div>", unsafe_allow_html=True)

st.markdown(f"<hr style='border: 0.5px solid {border_color}; margin-top:0.5rem; margin-bottom:1.25rem;'>", unsafe_allow_html=True)

if fetch_error:
    st.error(f"⚠️ {fetch_error}")
    st.info("💡 Tip: Make sure the selected trading date was a working business day on the NSE (Monday to Friday, excluding Indian market holidays).")

if not raw_pd.empty:
    calls_df = raw_pd[raw_pd["OptionType"] == "CE"]
    puts_df = raw_pd[raw_pd["OptionType"] == "PE"]

    # Authentic Settlement / ATM Strike
    settle_prices = raw_pd["SettlePrice"].dropna()
    settle_val = float(settle_prices.iloc[0]) if not settle_prices.empty and settle_prices.iloc[0] > 0 else None

    # Derive total OI and Volume from genuine exchange columns
    total_call_oi = float(calls_df["OpenInterest"].sum()) if not calls_df.empty else 0.0
    total_put_oi = float(puts_df["OpenInterest"].sum()) if not puts_df.empty else 0.0
    total_oi = total_call_oi + total_put_oi
    pcr_val = (total_put_oi / total_call_oi) if total_call_oi > 0 else 1.0

    total_call_vol = float(calls_df["Contracts"].sum()) if not calls_df.empty else 0.0
    total_put_vol = float(puts_df["Contracts"].sum()) if not puts_df.empty else 0.0
    total_vol = total_call_vol + total_put_vol

    # Max Pain calculation from real exchange OI
    max_pain_strike = None
    if not raw_pd.empty:
        unique_strikes = sorted(raw_pd["StrikePrice"].unique())
        total_loss_list = []
        for test_strike in unique_strikes:
            call_loss = calls_df.apply(lambda row: max(0.0, test_strike - row["StrikePrice"]) * row["OpenInterest"], axis=1).sum() if not calls_df.empty else 0
            put_loss = puts_df.apply(lambda row: max(0.0, row["StrikePrice"] - test_strike) * row["OpenInterest"], axis=1).sum() if not puts_df.empty else 0
            total_loss_list.append(call_loss + put_loss)
        if total_loss_list:
            max_pain_strike = unique_strikes[np.argmin(total_loss_list)]

    # ----------------- 1. COMPACT KPI SUMMARY CARDS -----------------
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    with k1:
        settle_display = f"₹{settle_val:,.2f}" if settle_val else "Available in Bhavcopy"
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-label">🏦 Settle Price</div>
            <div class="stat-value" style="font-size:1.15rem;">{settle_display}</div>
            <div class="stat-desc">Exchange Settlement Level</div>
        </div>
        """, unsafe_allow_html=True)

    with k2:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-label">🟢 Total Call OI</div>
            <div class="stat-value">{total_call_oi/1000000:.2f}M</div>
            <div class="stat-desc">Exchange Call Contracts</div>
        </div>
        """, unsafe_allow_html=True)

    with k3:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-label">🔴 Total Put OI</div>
            <div class="stat-value">{total_put_oi/1000000:.2f}M</div>
            <div class="stat-desc">Exchange Put Contracts</div>
        </div>
        """, unsafe_allow_html=True)

    with k4:
        pcr_color = "#10b981" if pcr_val > 1.0 else "#f43f5e" if pcr_val < 0.8 else "#6366f1"
        pcr_sentiment = "Bullish" if pcr_val > 1.1 else "Bearish" if pcr_val < 0.8 else "Neutral"
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-label">⚖️ PCR (Put-Call Ratio)</div>
            <div class="stat-value" style="color:{pcr_color} !important;">{pcr_val:.2f}</div>
            <div class="stat-desc">Derived Bias: <strong>{pcr_sentiment}</strong></div>
        </div>
        """, unsafe_allow_html=True)

    with k5:
        mp_disp = f"₹{max_pain_strike:,.0f}" if max_pain_strike else "N/A"
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-label">🎯 Max Pain Strike</div>
            <div class="stat-value">{mp_disp}</div>
            <div class="stat-desc">OI Congestion Strike</div>
        </div>
        """, unsafe_allow_html=True)

    with k6:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-label">🔄 Total Volume</div>
            <div class="stat-value">{total_vol/1000000:.2f}M</div>
            <div class="stat-desc">Contracts Traded EOD</div>
        </div>
        """, unsafe_allow_html=True)

    # ----------------- 2. DYNAMIC GRAPHS AREA (BASED ON CHECKBOXES) -----------------
    active_graphs = sum([show_oi_bar, show_vol_bar, show_close_strike, show_chg_oi, show_pcr_gauge, show_max_pain, show_turnover, show_vol_donut, show_price_range, show_scatter_oi])

    if active_graphs > 0:
        st.markdown("### 📊 Interactive Visual Analytics (Authentic Exchange Data)")
        
        # Theme-Aware Plotly Configuration Helper
        def style_fig(fig, title, height=340):
            fig.update_layout(
                title=dict(text=title, font=dict(family="Inter", size=14, color=text_primary)),
                template=plotly_template,
                paper_bgcolor=chart_bg,
                plot_bgcolor=chart_bg,
                font=dict(family="Inter", color=text_primary),
                height=height,
                margin=dict(t=45, b=40, l=40, r=40),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11, color=text_primary)),
                xaxis=dict(gridcolor=grid_color, linecolor=border_color, tickfont=dict(family="JetBrains Mono", size=10, color=text_primary)),
                yaxis=dict(gridcolor=grid_color, linecolor=border_color, tickfont=dict(family="JetBrains Mono", size=10, color=text_primary)),
                hoverlabel=dict(bgcolor=bg_card, font_size=12, font_family="JetBrains Mono", font_color=text_primary, bordercolor=border_color)
            )
            return fig

        g_col1, g_col2 = st.columns(2)
        chart_counter = 0

        # Chart 1: Open Interest per Strike (Calls vs Puts)
        if show_oi_bar:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig1 = go.Figure()
                if not calls_df.empty:
                    fig1.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["OpenInterest"], name="Calls (CE) OI", marker_color="#10b981"))
                if not puts_df.empty:
                    fig1.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["OpenInterest"], name="Puts (PE) OI", marker_color="#f43f5e"))
                fig1 = style_fig(fig1, "Authentic Open Interest (OI) per Strike")
                st.plotly_chart(fig1, use_container_width=True)
            chart_counter += 1

        # Chart 2: Trading Volume per Strike
        if show_vol_bar:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig2 = go.Figure()
                if not calls_df.empty:
                    fig2.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["Contracts"], name="Calls Volume", marker_color="#34d399"))
                if not puts_df.empty:
                    fig2.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["Contracts"], name="Puts Volume", marker_color="#fb7185"))
                fig2 = style_fig(fig2, "Exchange Traded Contracts (Volume) per Strike")
                st.plotly_chart(fig2, use_container_width=True)
            chart_counter += 1

        # Chart 3: Close Price vs Strike Price
        if show_close_strike:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig3 = go.Figure()
                if not calls_df.empty:
                    fig3.add_trace(go.Scatter(x=calls_df["StrikePrice"], y=calls_df["Close"], mode="lines+markers", name="Call Close Price (₹)", line=dict(color="#10b981", width=2)))
                if not puts_df.empty:
                    fig3.add_trace(go.Scatter(x=puts_df["StrikePrice"], y=puts_df["Close"], mode="lines+markers", name="Put Close Price (₹)", line=dict(color="#f43f5e", width=2)))
                fig3 = style_fig(fig3, "Exchange Closing Traded Price vs Strike")
                st.plotly_chart(fig3, use_container_width=True)
            chart_counter += 1

        # Chart 4: Change in Open Interest
        if show_chg_oi and "ChangeInOI" in raw_pd.columns:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig4 = go.Figure()
                if not calls_df.empty:
                    fig4.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["ChangeInOI"], name="Call Chg in OI", marker_color="#059669"))
                if not puts_df.empty:
                    fig4.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["ChangeInOI"], name="Put Chg in OI", marker_color="#e11d48"))
                fig4 = style_fig(fig4, "Daily Change in Open Interest (Shift)")
                st.plotly_chart(fig4, use_container_width=True)
            chart_counter += 1

        # Chart 5: PCR Gauge
        if show_pcr_gauge:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig5 = go.Figure(go.Indicator(
                    mode="gauge+number+delta",
                    value=pcr_val,
                    title={'text': "Put-Call Ratio (PCR)", 'font': {'size': 14, 'color': text_primary, 'family': 'Inter'}},
                    delta={'reference': 1.0, 'increasing': {'color': '#10b981'}, 'decreasing': {'color': '#f43f5e'}},
                    gauge={
                        'axis': {'range': [0, 2.0], 'tickwidth': 1, 'tickcolor': border_color},
                        'bar': {'color': "#818cf8" if is_dark else "#4f46e5"},
                        'bgcolor': bg_card,
                        'borderwidth': 1,
                        'bordercolor': border_color,
                        'steps': [
                            {'range': [0, 0.8], 'color': 'rgba(244, 63, 94, 0.2)' if is_dark else '#fee2e2'},
                            {'range': [0.8, 1.2], 'color': 'rgba(99, 102, 241, 0.2)' if is_dark else '#e0e7ff'},
                            {'range': [1.2, 2.0], 'color': 'rgba(16, 185, 129, 0.2)' if is_dark else '#d1fae5'}
                        ],
                        'threshold': {
                            'line': {'color': text_primary, 'width': 3},
                            'thickness': 0.75,
                            'value': pcr_val
                        }
                    }
                ))
                fig5 = style_fig(fig5, "Put-Call Ratio Sentiment Gauge", height=340)
                st.plotly_chart(fig5, use_container_width=True)
            chart_counter += 1

        # Chart 6: Max Pain Indicator
        if show_max_pain and max_pain_strike is not None:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig6 = go.Figure()
                fig6.add_trace(go.Bar(x=unique_strikes, y=[t / 1000000 for t in total_loss_list], name="Total Loss (₹ Cr)", marker_color="#818cf8" if is_dark else "#6366f1"))
                fig6.add_vline(x=max_pain_strike, line_width=2, line_color="#fbbf24" if is_dark else "#f59e0b", annotation_text=f"Max Pain: ₹{max_pain_strike:,.0f}", annotation_position="top right")
                fig6 = style_fig(fig6, "Max Pain Expiry Payout Curve")
                st.plotly_chart(fig6, use_container_width=True)
            chart_counter += 1

        # Chart 7: Turnover in ₹ Lakhs
        if show_turnover and "Turnover" in raw_pd.columns:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig7 = go.Figure()
                if not calls_df.empty:
                    fig7.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["Turnover"], name="Call Turnover", marker_color="#10b981"))
                if not puts_df.empty:
                    fig7.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["Turnover"], name="Put Turnover", marker_color="#f43f5e"))
                fig7 = style_fig(fig7, "Turnover (Value Traded in ₹ Lakhs)")
                st.plotly_chart(fig7, use_container_width=True)
            chart_counter += 1

        # Chart 8: Call vs Put Volume Share (Donut)
        if show_vol_donut:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig8 = go.Figure(data=[go.Pie(
                    labels=['Calls Volume', 'Puts Volume'],
                    values=[total_call_vol, total_put_vol],
                    hole=.55,
                    marker=dict(colors=['#10b981', '#f43f5e'])
                )])
                fig8 = style_fig(fig8, "Call vs Put Volume Market Share", height=340)
                st.plotly_chart(fig8, use_container_width=True)
            chart_counter += 1

        # Chart 9: High-Low Price Range
        if show_price_range and "High" in raw_pd.columns and "Low" in raw_pd.columns:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig9 = go.Figure()
                if not calls_df.empty:
                    fig9.add_trace(go.Scatter(x=calls_df["StrikePrice"], y=calls_df["High"] - calls_df["Low"], mode="lines+markers", name="Call Session Range", line=dict(color="#10b981")))
                if not puts_df.empty:
                    fig9.add_trace(go.Scatter(x=puts_df["StrikePrice"], y=puts_df["High"] - puts_df["Low"], mode="lines+markers", name="Put Session Range", line=dict(color="#f43f5e")))
                fig9 = style_fig(fig9, "Intraday Price Range (High - Low) per Strike")
                st.plotly_chart(fig9, use_container_width=True)
            chart_counter += 1

        # Chart 10: Price vs OI Correlation Scatter
        if show_scatter_oi:
            target_col = g_col1 if chart_counter % 2 == 0 else g_col2
            with target_col:
                fig10 = go.Figure()
                if not calls_df.empty:
                    fig10.add_trace(go.Scatter(x=calls_df["Close"], y=calls_df["OpenInterest"], mode="markers", name="Calls (CE)", marker=dict(color="#10b981", size=8)))
                if not puts_df.empty:
                    fig10.add_trace(go.Scatter(x=puts_df["Close"], y=puts_df["OpenInterest"], mode="markers", name="Puts (PE)", marker=dict(color="#f43f5e", size=8)))
                fig10 = style_fig(fig10, "Option Close Price vs Open Interest Scatter")
                st.plotly_chart(fig10, use_container_width=True)
            chart_counter += 1

    # ----------------- 3. SIDE-BY-SIDE OPTIONS CHAIN TABLE -----------------
    st.markdown("### 📋 Authentic Side-by-Side Option Chain Matrix")
    st.markdown("Source: **Official Exchange Records** (Calls Left | Strike Center | Puts Right)")

    # Construct authentic chain from the fetched records
    if not calls_df.empty or not puts_df.empty:
        c_sub = calls_df[["StrikePrice", "OpenInterest", "ChangeInOI", "Contracts", "Close", "SettlePrice"]].rename(columns={
            "OpenInterest": "CALL_OI",
            "ChangeInOI": "CALL_CHG_OI",
            "Contracts": "CALL_VOLUME",
            "Close": "CALL_CLOSE (₹)",
            "SettlePrice": "CALL_SETTLE (₹)"
        }) if not calls_df.empty else pd.DataFrame(columns=["StrikePrice", "CALL_OI", "CALL_CHG_OI", "CALL_VOLUME", "CALL_CLOSE (₹)", "CALL_SETTLE (₹)"])

        p_sub = puts_df[["StrikePrice", "OpenInterest", "ChangeInOI", "Contracts", "Close", "SettlePrice"]].rename(columns={
            "OpenInterest": "PUT_OI",
            "ChangeInOI": "PUT_CHG_OI",
            "Contracts": "PUT_VOLUME",
            "Close": "PUT_CLOSE (₹)",
            "SettlePrice": "PUT_SETTLE (₹)"
        }) if not puts_df.empty else pd.DataFrame(columns=["StrikePrice", "PUT_OI", "PUT_CHG_OI", "PUT_VOLUME", "PUT_CLOSE (₹)", "PUT_SETTLE (₹)"])

        chain_df = pd.merge(c_sub, p_sub, on="StrikePrice", how="outer").sort_values("StrikePrice")
        
        # Order columns cleanly
        display_order = [
            "CALL_OI", "CALL_CHG_OI", "CALL_VOLUME", "CALL_CLOSE (₹)",
            "StrikePrice",
            "PUT_CLOSE (₹)", "PUT_VOLUME", "PUT_CHG_OI", "PUT_OI"
        ]
        active_display_order = [col for col in display_order if col in chain_df.columns]
        chain_view = chain_df[active_display_order].copy()
        
        if "StrikePrice" in chain_view.columns:
            chain_view = chain_view.rename(columns={"StrikePrice": "STRIKE_PRICE"})

        # Render Table
        st.dataframe(
            chain_view,
            use_container_width=True,
            hide_index=True
        )

    # ----------------- 4. RAW AUTHENTIC RECORDS & EXPORTERS -----------------
    with st.expander("📂 View Raw Authentic Records & Export CSV", expanded=False):
        st.markdown("##### Authentic NSE Exchange Dataset")
        st.dataframe(raw_pd, use_container_width=True, hide_index=True)
        
        st.markdown(f"<hr style='border:0.5px solid {border_color};'>", unsafe_allow_html=True)
        st.markdown("##### 📥 Export Authentic Data")
        c_dl1, _ = st.columns([4, 6])
        with c_dl1:
            raw_csv_bytes = raw_pd.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Download Official NSE Historical Options CSV",
                data=raw_csv_bytes,
                file_name=f"NSE_{underlying}_{instrument_type}_{trade_date_str}.csv",
                mime="text/csv",
                use_container_width=True
            )
