# @title

import os
import re
import json
import time
import traceback
import logging
from datetime import datetime, date

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from data_ingestion import (
    get_arti_client, extract_response_text, call_arti,
    get_stock_quote_from_arti, extract_closing_price, extract_quote_date,
    fetch_live_quotes, MODEL_CHAT, MODEL_NEWS, MODEL_COUNCIL,
)
from analysis_framework import (
    calculate_portfolio, build_portfolio_summary, generate_news_analysis,
    generate_daily_brief, generate_council_analysis, validate_holdings,
)



# ============================================================
# 1. APP CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="PortfolioPulse AI",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

ARTI_BASE_URL = "https://api.artifin.ai/functions/v1/public-api/v1"

MODEL_CHAT = "arti-chat"
MODEL_NEWS = "arti-news"
MODEL_COUNCIL = "arti-council"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("PortfolioPulseAI")


# ============================================================
# 2. SESSION STATE
# ============================================================

DEFAULT_STATE = {
    "portfolio_df": None,
    "quote_data": None,
    "daily_brief": None,
    "news_analysis": None,
    "council_analysis": None,
    "council_model_used": None,
    "raw_quote_response": None,
    "last_updated": None,
    "quote_errors": None,
    "news_stream_error": None,
    "news_save_error": None,
    "news_analysis_file": None,
    "council_stream_error": None,
    "council_save_error": None,
    "council_analysis_file": None,
    "council_error_file": None,
    "generation_started": False
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# 3. ARTi CLIENT
# ============================================================



# ============================================================
# 4. RESPONSE NORMALIZATION
# ============================================================



# ============================================================
# 5. NORMAL ARTi MODEL CALL
# ============================================================



# ============================================================
# 6. ARTi STREAMING STOCK QUOTE
# ============================================================



# ============================================================
# 7. EXTRACT LATEST CLOSING PRICE
# ============================================================



# ============================================================
# 8. EXTRACT QUOTE DATE
# ============================================================



# ============================================================
# 9. FETCH ALL STOCK QUOTES
# ============================================================



# ============================================================
# 10. PORTFOLIO CALCULATION
# ============================================================



# ============================================================
# 11. PORTFOLIO SUMMARY
# ============================================================



# ============================================================
# 12. DAILY NEWS ANALYSIS
# ============================================================



# ============================================================
# 13. DAILY PORTFOLIO BRIEF
# ============================================================


# ============================================================
# 14. ARTi COUNCIL ANALYSIS
# ============================================================



# ============================================================
# 15. SIDEBAR - HOLDINGS INPUT
# ============================================================

st.sidebar.title("📊 PortfolioPulse AI")

st.sidebar.caption(
    "Your Personalized AI Investment Dashboard"
)

st.sidebar.divider()

st.sidebar.subheader("My Holdings")

st.sidebar.caption(
    "Enter ticker, shares and average cost. "
    "Current prices are retrieved through ARTi."
)

default_holdings = pd.DataFrame([
    {
        "ticker": "NVDA",
        "shares": 10.0,
        "avg_cost": 140.0
    },
    {
        "ticker": "MSFT",
        "shares": 5.0,
        "avg_cost": 400.0
    },
    {
        "ticker": "AAPL",
        "shares": 10.0,
        "avg_cost": 200.0
    }
])

if "input_holdings" not in st.session_state:
    st.session_state["input_holdings"] = default_holdings


edited_holdings = st.sidebar.data_editor(
    st.session_state["input_holdings"],
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    column_config={
        "ticker": st.column_config.TextColumn(
            "Ticker",
            help="US stock ticker",
            required=True
        ),
        "shares": st.column_config.NumberColumn(
            "Shares",
            min_value=0.000001,
            required=True
        ),
        "avg_cost": st.column_config.NumberColumn(
            "Average Cost ($)",
            min_value=0.0,
            required=True
        )
    }
)

st.session_state["input_holdings"] = edited_holdings


# ============================================================
# 16. VALIDATE HOLDINGS
# ============================================================



# ============================================================
# 17. GENERATE PORTFOLIO BUTTON
# ============================================================

st.sidebar.divider()

generate_button = st.sidebar.button(
    ("🚀 Generate Daily Portfolio Brief" if not st.session_state["generation_started"]
        else "✓ Portfolio Generation Already Used"
    ),
    type="primary",
    use_container_width=True,
    disabled=st.session_state["generation_started"]
)

if generate_button:

    st.session_state["generation_started"] = True
    try:

        holdings = validate_holdings(edited_holdings)

        st.session_state["quote_data"] = None
        st.session_state["portfolio_df"] = None
        st.session_state["daily_brief"] = None
        st.session_state["news_analysis"] = None
        st.session_state["council_analysis"] = None
        st.session_state["council_model_used"] = None
        st.session_state["quote_errors"] = None

        st.session_state["council_stream_error"] = None
        st.session_state["council_save_error"] = None

        with st.spinner(
            "Step 1/5: Retrieving stock quotes from ARTi..."
        ):

            quote_results = fetch_live_quotes(holdings)

        with st.spinner(
            "Step 2/5: Calculating portfolio..."
        ):

            portfolio_df = calculate_portfolio(
                holdings,
                quote_results
            )

        st.session_state["quote_data"] = quote_results
        st.session_state["portfolio_df"] = portfolio_df

        with st.spinner(
            "Step 3/5: Analyzing portfolio-related news..."
        ):

            news_analysis = generate_news_analysis(
                portfolio_df
            )

        st.session_state["news_analysis"] = news_analysis

        with st.spinner(
            "Step 4/5: Generating personalized daily brief..."
        ):

            daily_brief = generate_daily_brief(
                portfolio_df,
                news_analysis
            )

        st.session_state["daily_brief"] = daily_brief

        with st.spinner(
            "Step 5/5: ARTi Masters Roundtable is analyzing your portfolio..."
        ):

            council_analysis = generate_council_analysis(
                portfolio_df
            )

        st.session_state["council_analysis"] = council_analysis

        st.session_state["last_updated"] = (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        st.sidebar.success(
            "Portfolio analysis completed!"
        )

    except Exception as e:

        st.session_state["quote_errors"] = str(e)

        st.sidebar.error(str(e))


# ============================================================
# 18. MAIN PAGE HEADER
# ============================================================

st.title("📈 PortfolioPulse AI")

st.markdown(
    """
    Your personalized AI-powered investment dashboard.

    Monitor portfolio performance, understand market news,
    and receive AI-generated daily investment insights.
    """
)

st.divider()


# ============================================================
# 19. ERROR DISPLAY
# ============================================================

if st.session_state["quote_errors"]:

    st.error(
        "Portfolio generation failed."
    )

    st.code(
        st.session_state["quote_errors"]
    )

    with st.expander(
        "View ARTi Raw Quote Response",
        expanded=True
    ):

        st.code(
            st.session_state.get(
                "raw_quote_response"
            ) or "No raw response available.",
            language="text"
        )


# ============================================================
# 20. DASHBOARD
# ============================================================

portfolio_df = st.session_state["portfolio_df"]

if portfolio_df is not None:

    summary = build_portfolio_summary(
        portfolio_df
    )

    st.subheader("Portfolio Overview")

    if st.session_state["last_updated"]:

        st.caption(
            f"Analysis generated: "
            f"{st.session_state['last_updated']}"
        )

    # --------------------------------------------------------
    # KPI METRICS
    # --------------------------------------------------------

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Market Value",
        f"${summary['total_market_value']:,.2f}"
    )

    col2.metric(
        "Cost Basis",
        f"${summary['total_cost_basis']:,.2f}"
    )

    pnl = summary["total_unrealized_pnl"]

    col3.metric(
        "Unrealized P/L",
        f"${pnl:,.2f}",
        delta=f"{pnl:,.2f}"
    )

    return_pct = summary["total_return_pct"]

    col4.metric(
        "Portfolio Return",
        (
            f"{return_pct:.2f}%"
            if return_pct is not None
            else "N/A"
        )
    )

    st.divider()

    # --------------------------------------------------------
    # HOLDINGS TABLE
    # --------------------------------------------------------

    st.subheader("My Holdings")

    display_df = portfolio_df[
        [
            "ticker",
            "shares",
            "avg_cost",
            "current_price",
            "as_of",
            "market_value",
            "cost_basis",
            "unrealized_pnl",
            "return_pct",
            "portfolio_weight"
        ]
    ].copy()

    display_df = display_df.rename(
        columns={
            "ticker": "Ticker",
            "shares": "Shares",
            "avg_cost": "Average Cost ($)",
            "current_price": "Latest Close ($)",
            "as_of": "Quote Date",
            "market_value": "Market Value ($)",
            "cost_basis": "Cost Basis ($)",
            "unrealized_pnl": "Unrealized P/L ($)",
            "return_pct": "Return (%)",
            "portfolio_weight": "Portfolio Weight (%)"
        }
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Shares": st.column_config.NumberColumn(
                format="%.4f"
            ),
            "Average Cost ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Latest Close ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Market Value ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Cost Basis ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Unrealized P/L ($)": st.column_config.NumberColumn(
                format="$%.2f"
            ),
            "Return (%)": st.column_config.NumberColumn(
                format="%.2f%%"
            ),
            "Portfolio Weight (%)": st.column_config.NumberColumn(
                format="%.2f%%"
            )
        }
    )

    st.caption(
        "Prices are based on the latest closing prices returned "
        "by ARTi, not necessarily live intraday prices."
    )

    st.divider()

    # --------------------------------------------------------
    # CHARTS
    # --------------------------------------------------------

    st.subheader("Portfolio Analytics")

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:

        fig_allocation = px.pie(
            portfolio_df,
            names="ticker",
            values="market_value",
            title="Portfolio Allocation",
            hole=0.45
        )

        fig_allocation.update_traces(
            textposition="inside",
            textinfo="label+percent"
        )

        st.plotly_chart(
            fig_allocation,
            use_container_width=True
        )

    with chart_col2:

        pnl_df = portfolio_df.sort_values(
            "unrealized_pnl",
            ascending=True
        )

        fig_pnl = px.bar(
            pnl_df,
            x="ticker",
            y="unrealized_pnl",
            color="unrealized_pnl",
            title="Unrealized P/L by Stock",
            labels={
                "ticker": "Ticker",
                "unrealized_pnl": "Unrealized P/L ($)"
            },
            color_continuous_scale="RdYlGn"
        )

        st.plotly_chart(
            fig_pnl,
            use_container_width=True
        )

    st.divider()

    # --------------------------------------------------------
    # DAILY BRIEF
    # --------------------------------------------------------

    st.subheader("🤖 AI Daily Portfolio Brief")

    if st.session_state["daily_brief"]:

        st.markdown(
            st.session_state["daily_brief"]
        )

    else:

        st.info(
            "Generate your portfolio to view the daily brief."
        )

    st.divider()

    # --------------------------------------------------------
    # NEWS ANALYSIS
    # --------------------------------------------------------

    st.subheader("📰 Portfolio-Related News Analysis")

    if st.session_state["news_analysis"]:

        with st.expander(
            "View ARTi News Analysis",
            expanded=True
        ):

            st.markdown(
                st.session_state["news_analysis"]
            )

    else:

        st.info(
            "News analysis will appear after portfolio generation."
        )

    st.divider()

    # --------------------------------------------------------
    # ARTi COUNCIL
    # --------------------------------------------------------

    st.subheader("🎓 ARTi Masters Roundtable")

    st.markdown(
        """
        Multi-perspective investment analysis from five
        professional research perspectives.
        """
    )

    council_result = st.session_state.get(
        "council_analysis"
    )

    council_model_used = st.session_state.get(
        "council_model_used"
    )

    if council_model_used:

        if council_model_used == MODEL_COUNCIL:

            st.caption(
                "Analysis model: arti-council (Primary Model)"
            )

        elif council_model_used == MODEL_CHAT:

            st.caption(
                "Analysis model: arti-chat (Fallback Model)"
            )

    if council_result and council_result.strip():

        st.markdown(council_result)

    else:

        st.info(
            "Council analysis will appear automatically "
            "after portfolio generation."
        )



    st.divider()

    # --------------------------------------------------------
    # EXPORT
    # --------------------------------------------------------

    st.subheader("📥 Export Portfolio Analysis")

    export_col1, export_col2 = st.columns(2)

    export_data = {
        "generated_at": st.session_state["last_updated"],
        "portfolio_summary": summary,
        "holdings": portfolio_df.to_dict(
            orient="records"
        ),
        "daily_brief": st.session_state["daily_brief"],
        "news_analysis": st.session_state["news_analysis"],
        "council_analysis": st.session_state["council_analysis"],
        "council_model_used": st.session_state["council_model_used"]
    }

    with export_col1:

        st.download_button(
            label="Download JSON",
            data=json.dumps(
                export_data,
                ensure_ascii=False,
                indent=2,
                default=str
            ),
            file_name="portfoliopulse_ai.json",
            mime="application/json",
            use_container_width=True
        )

    with export_col2:

        markdown_export = f"""
# PortfolioPulse AI

Generated at: {st.session_state['last_updated']}

## Portfolio Summary

- Market Value: ${summary['total_market_value']:,.2f}
- Cost Basis: ${summary['total_cost_basis']:,.2f}
- Unrealized P/L: ${summary['total_unrealized_pnl']:,.2f}
- Portfolio Return: {
    f"{summary['total_return_pct']:.2f}%"
    if summary['total_return_pct'] is not None
    else "N/A"
}

## Holdings

{display_df.to_markdown(index=False)}

## Daily Brief

{st.session_state['daily_brief'] or "Not generated"}

## News Analysis

{st.session_state['news_analysis'] or "Not generated"}

## Council Analysis

Model used: {st.session_state['council_model_used'] or "Not available"}

{st.session_state['council_analysis'] or "Not generated"}
"""

        st.download_button(
            label="Download Markdown",
            data=markdown_export,
            file_name="portfoliopulse_ai.md",
            mime="text/markdown",
            use_container_width=True
        )


# ============================================================
# 21. LANDING PAGE
# ============================================================

else:

    st.info(
        "Enter your stock holdings in the left sidebar, "
        "then click Generate Daily Portfolio Brief."
    )

    st.subheader("What PortfolioPulse AI Provides")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.markdown("### 📊 Portfolio Tracking")

        st.write(
            "Retrieve stock closing prices through ARTi "
            "and calculate portfolio value, P/L and returns."
        )

    with col2:

        st.markdown("### 📰 AI News Analysis")

        st.write(
            "Analyze market news and identify potential "
            "impacts on your holdings."
        )

    with col3:

        st.markdown("### 🤖 AI Daily Brief")

        st.write(
            "Generate personalized daily portfolio insights "
            "and multi-perspective Council analysis."
        )

    st.divider()

    st.caption(
        "Powered by ARTi: arti-chat, arti-news and arti-council."
    )
