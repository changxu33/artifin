# PortfolioPulse AI

A Streamlit portfolio dashboard demo using ARTi's OpenAI-compatible API for quote retrieval and AI-powered portfolio/news commentary.

## Live demo
**Demo URL supplied by project owner:** https://unread-overnight-batch.ngrok-free.dev/

The public tunnel may be temporary or offline when the host notebook/runtime stops. For a reliable demo, run locally using the steps below.

## Features
- Editable holdings input (ticker, shares, average cost)
- ARTi-backed quote retrieval and response normalization
- Portfolio value, P/L, return, and position-weight calculations
- AI news analysis and personalized daily brief
- Masters Roundtable/Council portfolio analysis with fallback handling
- Interactive Streamlit dashboard and report export
- One-generation-per-session button lock

## Repository structure
```text
PortfolioPulse_AI/
├── app.py                  # Complete runnable Streamlit UI/workflow
├── data_ingestion.py        # ARTi client, quote retrieval, parsing and ingestion
├── analysis_framework.py    # Portfolio metrics and AI analysis functions
├── requirements.txt
├── .env.example
├── ONE_PAGE_EXPLANATION.md  # Problem, solution, design rationale
├── sample_output.md         # Output/report shape (illustrative, not live data)
└── README.md
```

## Run locally
Python 3.10+ recommended.

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
export ARTI_API_KEY="your_ARTi_API_key"  # macOS/Linux
# Windows PowerShell: $env:ARTI_API_KEY="your_ARTi_API_key"
streamlit run app.py
```

Then open the local URL shown by Streamlit, usually http://localhost:8501.

Alternatively, put the key in `.streamlit/secrets.toml`:
```toml
ARTI_API_KEY = "your_ARTi_API_key"
```

## API credential security
Do not commit API keys. The notebook source originally included a credential; it has been removed from this project and replaced with environment-variable / Streamlit-secrets configuration. **Revoke or rotate that exposed key in ARTi and use a new key.**

## Data flow
1. User edits portfolio holdings in the sidebar.
2. `data_ingestion.py` calls ARTi and parses quote/model responses.
3. `analysis_framework.py` validates holdings and computes portfolio metrics, then invokes ARTi analysis models.
4. `app.py` renders tables, KPIs, charts, narrative sections, and exports.

## Demo flow (5 minutes)
See `DEMO_SCRIPT_5_MIN.md`.

## Disclaimer
For educational and demonstration purposes only. AI output and upstream quote data can be wrong, delayed, incomplete, or unavailable. Not investment advice; not a trade execution system.

## Modular code structure

`app.py` is the Streamlit presentation and workflow layer. It imports and calls shared functions instead of re-implementing them:

- `data_ingestion.py`: ARTi client setup, API calls, quote retrieval, response parsing, quote extraction and retry logic.
- `analysis_framework.py`: portfolio calculations and summary, News analysis, Daily Brief, Council analysis, and holdings validation.

This separation keeps the UI focused on rendering and orchestration and avoids duplicate function definitions.
