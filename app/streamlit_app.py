"""Milestone 5: Interactive DBZ Power Level Extrapolation & Matchup Explorer.

Includes ONE small working Streamlit + Plotly layout reference so you can verify
``streamlit run app/streamlit_app.py`` immediately. Replace the placeholder data
and complete the TODO sections once Milestones 1–4 produce gold tables.

Usage:
    streamlit run app/streamlit_app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLD_PATH = PROJECT_ROOT / "data" / "gold" / "extrapolated_power_levels.csv"
DUCKDB_PATH = PROJECT_ROOT / "data" / "dbz.duckdb"

# ---------------------------------------------------------------------------
# WORKING REFERENCE EXAMPLE (Streamlit page setup + Plotly chart syntax)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="DBZ Power Level Extrapolation",
    page_icon="⚡",
    layout="wide",
)

st.title("DBZ Power Level Extrapolation & Battle Consistency Explorer")
st.caption(
    "Canonical Saiyan–Frieza readings modeled in log10 space and extrapolated "
    "through Androids, Cell, Majin Buu, and Dragon Ball Super."
)

# Sidebar filter pattern
selected_scale = st.sidebar.radio(
    "Display Scale",
    options=["Log10 Power", "Raw Power Level"],
    index=0,
)

# Tiny starter chart using placeholder canonical milestones so the app runs on Day 1
_starter_df = pd.DataFrame(
    {
        "Saga": ["Dragon Ball", "Saiyan Saga", "Frieza Saga"],
        "Goku_Peak_Log10": [2.41, 4.51, 8.18],
    }
)
fig_placeholder = px.line(
    _starter_df,
    x="Saga",
    y="Goku_Peak_Log10",
    markers=True,
    title="Starter Reference Chart (Replace with Gold Predictions)",
)
st.plotly_chart(fig_placeholder, use_container_width=True)

# ---------------------------------------------------------------------------
# YOUR TURN: Wire real DuckDB / Gold predictions & interactive panels
# ---------------------------------------------------------------------------
# TODO (Step 1): Add a cached loader ``@st.cache_data`` that reads
#   ``GOLD_PATH`` (or queries ``DUCKDB_PATH``) once Milestone 4 exports predictions.

# TODO (Step 2): Tab 1 — "Power Inflation Curve":
#   - Multi-select characters & sagas in sidebar
#   - Plot canonical points (solid markers) vs. extrapolated predictions (dashed +
#     shaded 90% prediction interval band using plotly.graph_objects.Scatter).

# TODO (Step 3): Tab 2 — "Dominance Index & Battle Consistency":
#   - Visualize dominance index per saga from your dbt marts
#   - Show canonical Winner > Loser validation accuracy & any model-disagreement battles.

# TODO (Step 4): Tab 3 — "What-If Matchup Explorer":
#   - Let the user pick Fighter A (saga + form) vs. Fighter B (saga + form)
#   - Display predicted log10 gap, win probability / interval overlap, and model diagnostics.
