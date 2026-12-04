# PortfolioPulse AI — One-page product explanation

## The problem
Individual investors often have to switch between a brokerage portfolio view, market-price lookups, financial-news feeds, and their own notes to understand what changed and what it may mean for the positions they own. The information is fragmented, repetitive to assemble, and difficult to turn into a personalized daily readout. A portfolio value or headline alone does not explain the possible implications for a particular set of holdings.

## What PortfolioPulse AI solves
PortfolioPulse AI brings a user's stock holdings into one lightweight dashboard. It retrieves price information through ARTi, calculates position and portfolio metrics, and generates AI-assisted news interpretation, a daily portfolio brief, and a multi-perspective “Masters Roundtable” analysis. The app is designed to help an investor review a portfolio more efficiently—not to execute trades or provide guaranteed forecasts.

## Chosen design and why
I chose a Streamlit web app because it provides a fast, interactive demo with a small Python codebase and no separate front-end stack. Users can enter or edit holdings in a sidebar, click Generate, and review metrics, tables, charts, and narrative analysis in one place. Pandas and NumPy support transparent portfolio calculations; Plotly makes portfolio composition and performance easier to scan; the OpenAI-compatible ARTi API supplies price/news/LLM capabilities behind clearly separated model calls. The application separates ingestion and response normalization from portfolio calculations and AI analysis, making the project easier to test and extend. API credentials are read from an environment variable or Streamlit secrets rather than embedded in source.

## Workflow
1. Enter ticker, shares, and average cost for each holding.
2. Request ARTi quote data and normalize model responses.
3. Calculate market value, unrealized profit/loss, return, and portfolio weight.
4. Generate news analysis, a daily brief, and Council-style portfolio commentary.
5. Review dashboard outputs and export a Markdown/JSON report.

## Limitations and responsible use
Quote freshness and completeness depend on the upstream ARTi response. AI-generated commentary may be inaccurate or incomplete and should be checked against primary sources. This is an educational/demo decision-support tool, not investment advice. The current demo uses an API-backed workflow; users need their own valid ARTi API key to run it locally.
