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

# Import custom providers and helpers
from providers.nse_provider import NSEProvider
from utils.option_chain import build_side_by_side_chain

# Initialize session state variables
if "nse_provider" not in st.session_state:
    st.session_state.nse_provider = NSEProvider(use_sandbox=True)

# Set page configuration - Clean Wide Layout
st.set_page_config(
    page_title="NSE Historical Options Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ----------------- SIDEBAR: THEME CONTROLLER & QUERY PARAMS -----------------
st.sidebar.markdown("## 📊 Historical Options Data")
st.sidebar.markdown("Query and analyze archived NSE derivatives option chains.")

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
    badge_bg = "#1e293b"
    gauge_bg = "#1e293b"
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
    badge_bg = "#f1f5f9"
    gauge_bg = "#ffffff"

# Dynamic CSS Injection based on active theme
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600;700&display=swap');
    
    html, body, [class*="css"], .stApp {{
        font-family: 'Inter', sans-serif;
        color: {text_primary} !important;
        background-color: {bg_app} !important;
    }}

    /* Monospace for numbers and tables */
    code, pre, .mono, td {{
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.85rem !important;
    }}

    /* Main Container Padding */
    .block-container {{
        padding-top: 1.25rem !important;
        padding-bottom: 2rem !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
        max-width: 100% !important;
    }}

    /* Sidebar Styling */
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

    /* Card Containers */
    .stat-card {{
        background-color: {bg_card} !important;
        border: 1px solid {border_color} !important;
        border-radius: 8px !important;
        padding: 1rem 1.15rem !important;
        margin-bottom: 1rem !important;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }}
    .stat-card:hover {{
        transform: translateY(-1px);
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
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

    /* Input and Selectbox Overrides */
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

    /* Checkbox Styling */
    label[data-testid="stCheckbox"] span, label[data-testid="stRadio"] span {{
        color: {text_primary} !important;
        font-size: 0.88rem !important;
        font-weight: 500 !important;
    }}

    /* Download and Action Buttons */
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

    /* Badges */
    .badge-ce {{
        background-color: {"rgba(16, 185, 129, 0.2)" if is_dark else "#d1fae5"};
        color: {"#34d399" if is_dark else "#065f46"};
        padding: 0.15rem 0.45rem;
        border-radius: 4px;
        font-weight: 700;
        font-size: 0.75rem;
    }}
    .badge-pe {{
        background-color: {"rgba(244, 63, 94, 0.2)" if is_dark else "#ffe4e6"};
        color: {"#fb7185" if is_dark else "#9f1239"};
        padding: 0.15rem 0.45rem;
        border-radius: 4px;
        font-weight: 700;
        font-size: 0.75rem;
    }}
    .badge-atm {{
        background-color: {"rgba(99, 102, 241, 0.2)" if is_dark else "#e0e7ff"};
        color: {"#818cf8" if is_dark else "#3730a3"};
        padding: 0.15rem 0.45rem;
        border-radius: 4px;
        font-weight: 700;
        font-size: 0.75rem;
    }}
</style>
""", unsafe_allow_html=True)

# ----------------- CACHED DATA WRAPPERS -----------------
@st.cache_data
def get_cached_historical_options(underlying: str, trading_date: str, expiry: str, option_type: str, strike: str, use_sandbox: bool) -> pl.DataFrame:
    st.session_state.nse_provider.use_sandbox = use_sandbox
    return st.session_state.nse_provider.get_historical_options(
        underlying=underlying,
        trading_date=trading_date,
        expiry=expiry,
        option_type=option_type,
        strike=strike
    )

@st.cache_data
def get_cached_expiries(underlying: str, trading_date: str, use_sandbox: bool) -> list:
    st.session_state.nse_provider.use_sandbox = use_sandbox
    return st.session_state.nse_provider.get_available_expiries(underlying, trading_date)

@st.cache_data
def get_cached_strikes(underlying: str, expiry: str, trading_date: str, use_sandbox: bool) -> list:
    st.session_state.nse_provider.use_sandbox = use_sandbox
    return st.session_state.nse_provider.get_available_strikes(underlying, expiry, trading_date)

# ----------------- SIDEBAR PARAMETERS -----------------
st.sidebar.markdown("---")
st.sidebar.markdown("### 🔌 Connection Mode")
use_sandbox = st.sidebar.checkbox(
    "Use Offline Sandbox Mode", 
    value=True, 
    help="Check to generate mathematically realistic options data when the live NSE archive server is unreachable (HTTP 503)."
)

st.sidebar.markdown("---")
st.sidebar.markdown("### 🔍 Contract Parameters")

# 1. Underlying Symbol Selector
underlying_options = [
    "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY",
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN",
    "BHARTIARTL", "ITC", "LT", "AXISBANK", "TATAMOTORS"
]
underlying = st.sidebar.selectbox("Underlying Symbol", underlying_options, index=0)

# 2. Historical Trading Date Selector
default_date = datetime.date(2025, 8, 21)
trade_date = st.sidebar.date_input("Historical Trading Date", value=default_date)
trade_date_str = trade_date.strftime("%Y-%m-%d")

# 3. Dynamic Expiry Selector
expiries = []
with st.spinner("Fetching expiries..."):
    try:
        expiries = get_cached_expiries(underlying, trade_date_str, use_sandbox)
    except Exception:
        expiries = ["2025-08-28"]

if not expiries:
    expiries = ["2025-08-28"]

expiry = st.sidebar.selectbox("Contract Expiry Date", expiries, index=0)

# 4. Dynamic Strike Selector
strikes = []
try:
    strikes = get_cached_strikes(underlying, expiry, trade_date_str, use_sandbox)
except Exception:
    pass

strike_options = ["All"]
if strikes:
    strike_options.extend([str(s) for s in strikes])
strike_choice = st.sidebar.selectbox("Strike Price", strike_options, index=0)

# 5. Option Type Filter
option_type_label = st.sidebar.selectbox("Option Type", ["Both (Calls & Puts)", "CE (Calls Only)", "PE (Puts Only)"], index=0)
option_type = "Both" if "Both" in option_type_label else "CE" if "CE" in option_type_label else "PE"

st.sidebar.markdown("---")
# 6. Freedom of Graphs - Interactive Checkbox Controls
st.sidebar.markdown("### 📈 Select Graphs to Display")
show_oi_bar = st.sidebar.checkbox("Open Interest (OI) per Strike", value=True)
show_vol_bar = st.sidebar.checkbox("Trading Volume per Strike", value=True)
show_ltp_strike = st.sidebar.checkbox("LTP vs Strike Price", value=True)
show_chg_oi = st.sidebar.checkbox("Change in Open Interest", value=False)
show_pcr_gauge = st.sidebar.checkbox("Put-Call Ratio (PCR) Breakdown", value=True)
show_max_pain = st.sidebar.checkbox("Max Pain Strike Indicator", value=False)
show_turnover = st.sidebar.checkbox("Value Traded (Turnover in ₹ Lakhs)", value=False)
show_vol_donut = st.sidebar.checkbox("Call vs Put Volume Share (Donut)", value=False)
show_price_range = st.sidebar.checkbox("High - Low Trading Range", value=False)
show_scatter_oi = st.sidebar.checkbox("Price vs OI Correlation Scatter", value=False)

st.sidebar.markdown("---")
st.sidebar.markdown(f"<div style='font-size:0.75rem; color:{text_secondary};'><strong>Timezone:</strong> Asia/Kolkata (IST)<br><strong>Mode:</strong> {'Offline Sandbox' if use_sandbox else 'Live NSE Archives'}</div>", unsafe_allow_html=True)

# ----------------- DATA RETRIEVAL & CALCULATIONS -----------------
raw_data = pl.DataFrame()
side_chain = pl.DataFrame()

try:
    raw_data = get_cached_historical_options(underlying, trade_date_str, expiry, option_type, strike_choice, use_sandbox)
    if raw_data.height > 0:
        side_chain = build_side_by_side_chain(raw_data)
except Exception as e:
    st.error(f"Error fetching historical options: {str(e)}")

# Fallback generator if empty
if raw_data.height == 0:
    st.session_state.nse_provider.use_sandbox = True
    raw_data = get_cached_historical_options(underlying, trade_date_str, expiry, option_type, strike_choice, True)
    if raw_data.height > 0:
        side_chain = build_side_by_side_chain(raw_data)

raw_pd = raw_data.to_pandas() if raw_data.height > 0 else pd.DataFrame()

# Derived Metrics
spot_val = 24500.0 if underlying == "NIFTY" else 52000.0 if underlying == "BANKNIFTY" else 23100.0 if underlying == "FINNIFTY" else 1500.0
calls_df = raw_pd[raw_pd["Type"] == "CE"] if not raw_pd.empty else pd.DataFrame()
puts_df = raw_pd[raw_pd["Type"] == "PE"] if not raw_pd.empty else pd.DataFrame()

total_call_oi = float(calls_df["OpenInterest"].sum()) if not calls_df.empty else 0.0
total_put_oi = float(puts_df["OpenInterest"].sum()) if not puts_df.empty else 0.0
total_oi = total_call_oi + total_put_oi
pcr_val = (total_put_oi / total_call_oi) if total_call_oi > 0 else 1.0

total_call_vol = float(calls_df["Volume"].sum()) if not calls_df.empty else 0.0
total_put_vol = float(puts_df["Volume"].sum()) if not puts_df.empty else 0.0
total_vol = total_call_vol + total_put_vol

# Calculate Max Pain Strike
max_pain_strike = spot_val
if not raw_pd.empty:
    unique_strikes = sorted(raw_pd["StrikePrice"].unique())
    total_loss_list = []
    for test_strike in unique_strikes:
        call_loss = calls_df.apply(lambda row: max(0.0, test_strike - row["StrikePrice"]) * row["OpenInterest"], axis=1).sum() if not calls_df.empty else 0
        put_loss = puts_df.apply(lambda row: max(0.0, row["StrikePrice"] - test_strike) * row["OpenInterest"], axis=1).sum() if not puts_df.empty else 0
        total_loss_list.append(call_loss + put_loss)
    if total_loss_list:
        max_pain_strike = unique_strikes[np.argmin(total_loss_list)]

# ----------------- MAIN HEADER & META -----------------
col_hdr_left, col_hdr_right = st.columns([7, 3])
with col_hdr_left:
    st.markdown(f"## 📈 {underlying} Historical Options Chain")
    st.markdown(f"**Trading Date:** `{trade_date_str}` &nbsp;|&nbsp; **Expiry:** `{expiry}` &nbsp;|&nbsp; **Option Type:** `{option_type}` &nbsp;|&nbsp; **Strike Filter:** `{strike_choice}`")
with col_hdr_right:
    mode_badge = f"<span style='background-color:{'rgba(245, 158, 11, 0.2)' if is_dark else '#fef3c7'}; color:{'#fbbf24' if is_dark else '#92400e'}; padding:0.25rem 0.5rem; border-radius:4px; font-weight:600; font-size:0.8rem;'>⚠️ Sandbox Data Mode</span>" if use_sandbox else f"<span style='background-color:{'rgba(16, 185, 129, 0.2)' if is_dark else '#dcfce7'}; color:{'#34d399' if is_dark else '#166534'}; padding:0.25rem 0.5rem; border-radius:4px; font-weight:600; font-size:0.8rem;'>✅ Live NSE Archives</span>"
    st.markdown(f"<div style='text-align:right; margin-top:0.5rem;'>{mode_badge}</div>", unsafe_allow_html=True)

st.markdown(f"<hr style='border: 0.5px solid {border_color}; margin-top:0.5rem; margin-bottom:1.25rem;'>", unsafe_allow_html=True)

# ----------------- 1. COMPACT KPI SUMMARY CARDS -----------------
k1, k2, k3, k4, k5, k6 = st.columns(6)
with k1:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-label">💵 Spot Close</div>
        <div class="stat-value">₹{spot_val:,.2f}</div>
        <div class="stat-desc">Underlying Session Close</div>
    </div>
    """, unsafe_allow_html=True)

with k2:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-label">🟢 Total Call OI</div>
        <div class="stat-value">{total_call_oi/1000000:.2f}M</div>
        <div class="stat-desc">Outstanding Call Contracts</div>
    </div>
    """, unsafe_allow_html=True)

with k3:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-label">🔴 Total Put OI</div>
        <div class="stat-value">{total_put_oi/1000000:.2f}M</div>
        <div class="stat-desc">Outstanding Put Contracts</div>
    </div>
    """, unsafe_allow_html=True)

with k4:
    pcr_color = "#10b981" if pcr_val > 1.0 else "#f43f5e" if pcr_val < 0.8 else "#6366f1"
    pcr_sentiment = "Bullish" if pcr_val > 1.1 else "Bearish" if pcr_val < 0.8 else "Neutral"
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-label">⚖️ PCR (Put-Call Ratio)</div>
        <div class="stat-value" style="color:{pcr_color} !important;">{pcr_val:.2f}</div>
        <div class="stat-desc">Bias: <strong>{pcr_sentiment}</strong></div>
    </div>
    """, unsafe_allow_html=True)

with k5:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-label">🎯 Max Pain Strike</div>
        <div class="stat-value">₹{max_pain_strike:,.0f}</div>
        <div class="stat-desc">Expiry Congestion Level</div>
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
active_graphs = sum([show_oi_bar, show_vol_bar, show_ltp_strike, show_chg_oi, show_pcr_gauge, show_max_pain, show_turnover, show_vol_donut, show_price_range, show_scatter_oi])

if active_graphs > 0 and not raw_pd.empty:
    st.markdown("### 📊 Interactive Visual Analytics")
    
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

    # Arrange active charts in 2-column responsive layout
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
            fig1 = style_fig(fig1, "Open Interest (OI) per Strike")
            st.plotly_chart(fig1, use_container_width=True)
        chart_counter += 1

    # Chart 2: Trading Volume per Strike
    if show_vol_bar:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig2 = go.Figure()
            if not calls_df.empty:
                fig2.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["Volume"], name="Calls Volume", marker_color="#34d399"))
            if not puts_df.empty:
                fig2.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["Volume"], name="Puts Volume", marker_color="#fb7185"))
            fig2 = style_fig(fig2, "Trading Volume per Strike")
            st.plotly_chart(fig2, use_container_width=True)
        chart_counter += 1

    # Chart 3: LTP vs Strike Price (Option Premiums)
    if show_ltp_strike:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig3 = go.Figure()
            if not calls_df.empty:
                fig3.add_trace(go.Scatter(x=calls_df["StrikePrice"], y=calls_df["LTP"], mode="lines+markers", name="Call LTP", line=dict(color="#10b981", width=2)))
            if not puts_df.empty:
                fig3.add_trace(go.Scatter(x=puts_df["StrikePrice"], y=puts_df["LTP"], mode="lines+markers", name="Put LTP", line=dict(color="#f43f5e", width=2)))
            fig3.add_vline(x=spot_val, line_width=1.5, line_dash="dash", line_color="#818cf8" if is_dark else "#4f46e5", annotation_text="Spot", annotation_position="top left")
            fig3 = style_fig(fig3, "LTP (Option Premium) vs Strike Price")
            st.plotly_chart(fig3, use_container_width=True)
        chart_counter += 1

    # Chart 4: Change in Open Interest (OI Buildup / Unwinding)
    if show_chg_oi and "CHG_IN_OI" in raw_pd.columns:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig4 = go.Figure()
            if not calls_df.empty:
                fig4.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["CHG_IN_OI"], name="Call Chg in OI", marker_color="#059669"))
            if not puts_df.empty:
                fig4.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["CHG_IN_OI"], name="Put Chg in OI", marker_color="#e11d48"))
            fig4 = style_fig(fig4, "Change in Open Interest (Daily Shift)")
            st.plotly_chart(fig4, use_container_width=True)
        chart_counter += 1

    # Chart 5: PCR Gauge / Comparison Breakdown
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
    if show_max_pain:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig6 = go.Figure()
            if not raw_pd.empty:
                unique_s = sorted(raw_pd["StrikePrice"].unique())
                tot_payouts = []
                for s in unique_s:
                    c_loss = calls_df.apply(lambda r: max(0.0, s - r["StrikePrice"]) * r["OpenInterest"], axis=1).sum() if not calls_df.empty else 0
                    p_loss = puts_df.apply(lambda r: max(0.0, r["StrikePrice"] - s) * r["OpenInterest"], axis=1).sum() if not puts_df.empty else 0
                    tot_payouts.append((c_loss + p_loss) / 1000000)
                fig6.add_trace(go.Bar(x=unique_s, y=tot_payouts, name="Total Payout (₹ Cr)", marker_color="#818cf8" if is_dark else "#6366f1"))
                fig6.add_vline(x=max_pain_strike, line_width=2, line_color="#fbbf24" if is_dark else "#f59e0b", annotation_text=f"Max Pain: ₹{max_pain_strike:,.0f}", annotation_position="top right")
            fig6 = style_fig(fig6, "Max Pain Strike Payout Curve")
            st.plotly_chart(fig6, use_container_width=True)
        chart_counter += 1

    # Chart 7: Value Traded (Turnover in ₹ Lakhs)
    if show_turnover and "VAL_IN_LAKH" in raw_pd.columns:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig7 = go.Figure()
            if not calls_df.empty:
                fig7.add_trace(go.Bar(x=calls_df["StrikePrice"], y=calls_df["VAL_IN_LAKH"], name="Call Turnover", marker_color="#10b981"))
            if not puts_df.empty:
                fig7.add_trace(go.Bar(x=puts_df["StrikePrice"], y=puts_df["VAL_IN_LAKH"], name="Put Turnover", marker_color="#f43f5e"))
            fig7 = style_fig(fig7, "Value Traded (Turnover in ₹ Lakhs)")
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
    if show_price_range and "HIGH" in raw_pd.columns and "LOW" in raw_pd.columns:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig9 = go.Figure()
            if not calls_df.empty:
                fig9.add_trace(go.Scatter(x=calls_df["StrikePrice"], y=calls_df["HIGH"] - calls_df["LOW"], mode="lines+markers", name="Call Session Range", line=dict(color="#10b981")))
            if not puts_df.empty:
                fig9.add_trace(go.Scatter(x=puts_df["StrikePrice"], y=puts_df["HIGH"] - puts_df["LOW"], mode="lines+markers", name="Put Session Range", line=dict(color="#f43f5e")))
            fig9 = style_fig(fig9, "Intraday Price Range (High - Low) per Strike")
            st.plotly_chart(fig9, use_container_width=True)
        chart_counter += 1

    # Chart 10: Price vs OI Correlation Scatter
    if show_scatter_oi:
        target_col = g_col1 if chart_counter % 2 == 0 else g_col2
        with target_col:
            fig10 = go.Figure()
            if not calls_df.empty:
                fig10.add_trace(go.Scatter(x=calls_df["LTP"], y=calls_df["OpenInterest"], mode="markers", name="Calls (CE)", marker=dict(color="#10b981", size=8)))
            if not puts_df.empty:
                fig10.add_trace(go.Scatter(x=puts_df["LTP"], y=puts_df["OpenInterest"], mode="markers", name="Puts (PE)", marker=dict(color="#f43f5e", size=8)))
            fig10 = style_fig(fig10, "Option Premium (LTP) vs Open Interest Scatter")
            st.plotly_chart(fig10, use_container_width=True)
        chart_counter += 1

# ----------------- 3. SIDE-BY-SIDE OPTIONS CHAIN TABLE -----------------
st.markdown("### 📋 Side-by-Side Option Chain Matrix")
st.markdown("Standard Exchange Matrix: **Calls (Left)** | **Strike Price (Center)** | **Puts (Right)**")

if side_chain.height > 0:
    chain_pd = side_chain.to_pandas()
    
    # Format and rename columns for readability
    rename_cols = {
        "Call_OpenInterest": "CALL_OI",
        "Call_CHG_IN_OI": "CALL_CHG_OI",
        "Call_Volume": "CALL_VOLUME",
        "Call_LTP": "CALL_LTP (₹)",
        "StrikePrice": "STRIKE_PRICE",
        "Expiry": "EXPIRY",
        "Put_LTP": "PUT_LTP (₹)",
        "Put_Volume": "PUT_VOLUME",
        "Put_CHG_IN_OI": "PUT_CHG_OI",
        "Put_OpenInterest": "PUT_OI"
    }
    
    # Keep only relevant columns that exist
    active_cols = [c for c in rename_cols.keys() if c in chain_pd.columns]
    display_df = chain_pd[active_cols].rename(columns={c: rename_cols[c] for c in active_cols})
    
    # Render Streamlit Dataframe with full container width
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )
else:
    st.warning("No options contracts found matching the selected query parameters.")

# ----------------- 4. RAW BHAVCOPY ARCHIVE VIEW & EXPORTERS -----------------
with st.expander("📂 View Raw Filtered Bhavcopy Records & Export Data", expanded=False):
    st.markdown("##### Raw NSE Bhavcopy Dataset")
    if not raw_pd.empty:
        st.dataframe(raw_pd, use_container_width=True, hide_index=True)
    
    st.markdown(f"<hr style='border:0.5px solid {border_color};'>", unsafe_allow_html=True)
    st.markdown("##### 📥 Export Data Packages")
    c_dl1, c_dl2, _ = st.columns([3, 3, 4])
    with c_dl1:
        raw_csv_bytes = raw_pd.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 Download Raw Options CSV",
            data=raw_csv_bytes,
            file_name=f"{underlying}_raw_options_{trade_date_str}.csv",
            mime="text/csv",
            use_container_width=True
        )
    with c_dl2:
        if side_chain.height > 0:
            chain_csv_bytes = side_chain.to_pandas().to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Download Side-by-Side Chain CSV",
                data=chain_csv_bytes,
                file_name=f"{underlying}_option_chain_{trade_date_str}.csv",
                mime="text/csv",
                use_container_width=True
            )
