"""Milestone 5: Interactive DBZ Subarc Power Level Extrapolation & Form Explorer.

Displays canonical Dragon Ball through Frieza Saga power levels alongside all 11
post-Frieza DBZ subarcs (Trunks → Kid Buu), per-form power multipliers, battle-outcome
consistency diagnostics, and an interactive form-aware matchup explorer.

Usage:
    streamlit run app/streamlit_app.py
"""

import base64
import html
import importlib
import math
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import src.modeling.features as _features
importlib.reload(_features)
import src.modeling.train_extrapolate as _train_extrapolate
importlib.reload(_train_extrapolate)
_form_log10_multiplier = _train_extrapolate._form_log10_multiplier
evaluate_ordinal_battle_consistency = _train_extrapolate.evaluate_ordinal_battle_consistency
_extract_battle_constraints = _train_extrapolate._extract_battle_constraints

GOLD_PATH = PROJECT_ROOT / "data" / "gold" / "extrapolated_power_levels.csv"
FORMS_PATH = PROJECT_ROOT / "data" / "gold" / "extrapolated_form_power_levels.csv"
DUCKDB_PATH = PROJECT_ROOT / "data" / "dbz.duckdb"
PORTRAITS_DIR = PROJECT_ROOT / "app" / "assets" / "characters"
BODIES_DIR = PROJECT_ROOT / "app" / "assets" / "bodies"

Z_FIGHTERS = {
    "Goku",
    "Vegeta",
    "Gohan",
    "Piccolo",
    "Future Trunks",
    "Trunks",
    "Goten",
    "Gotenks",
    "Vegito",
    "Krillin",
    "Tien",
    "Yamcha",
    "Chiaotzu",
    "Master Roshi",
}

SUBARC_ORDER = [
    "Emperor Pilaf Saga",
    "Tournament Saga",
    "Red Ribbon Army Saga",
    "Fortuneteller Baba Saga",
    "Tien Shinhan Saga",
    "King Piccolo Saga",
    "Piccolo Jr. Saga",
    "Raditz Saga",
    "Vegeta Saga",
    "Namek Saga",
    "Captain Ginyu Saga",
    "Frieza Saga",
    "Trunks Saga",
    "Androids Saga",
    "Imperfect Cell Saga",
    "Perfect Cell Saga",
    "Cell Games Saga",
    "Great Saiyaman Saga",
    "World Tournament Saga",
    "Babidi Saga",
    "Majin Buu Saga",
    "Fusion Saga",
    "Kid Buu Saga",
]

# Major arcs, following the Dragon Ball Wiki "List of Sagas" groups. The Trunks Saga sits in the wiki's
# Frieza-Androids Interlude; it folds into the Androids arc here so DBZ reads as four major arcs.
# Our Red Ribbon Army Saga already covers the wiki's General Blue and Commander Red sagas.
ARC_GROUPS: list[tuple[str, str, list[str]]] = [
    ("Son Goku's Boyhood", "Dragon Ball", ["Emperor Pilaf Saga", "Tournament Saga"]),
    ("Red Ribbon Army", "Dragon Ball", ["Red Ribbon Army Saga", "Fortuneteller Baba Saga"]),
    ("Piccolo", "Dragon Ball", ["Tien Shinhan Saga", "King Piccolo Saga", "Piccolo Jr. Saga"]),
    ("Saiyan", "Dragon Ball Z", ["Raditz Saga", "Vegeta Saga"]),
    ("Frieza", "Dragon Ball Z", ["Namek Saga", "Captain Ginyu Saga", "Frieza Saga"]),
    ("Androids", "Dragon Ball Z", ["Trunks Saga", "Androids Saga", "Imperfect Cell Saga", "Perfect Cell Saga", "Cell Games Saga"]),
    ("Majin Buu", "Dragon Ball Z", ["Great Saiyaman Saga", "World Tournament Saga", "Babidi Saga", "Majin Buu Saga", "Fusion Saga", "Kid Buu Saga"]),
]
SAGA_TO_ARC = {saga: arc for arc, _, sagas in ARC_GROUPS for saga in sagas}
ARC_SAGAS = {arc: sagas for arc, _, sagas in ARC_GROUPS}
WHOLE_ARC = "Whole arc (each fighter's peak)"


def arc_label(arc: str) -> str:
    return f"{arc} Arc"


def saga_label(saga: str) -> str:
    """'Androids › Cell Games' style label so every saga shows the arc it folds under."""
    return f"{SAGA_TO_ARC.get(saga, '')} › {saga.replace(' Saga', '')}"


def peak_per_fighter(d: pd.DataFrame, value_col: str = "val_raw") -> pd.DataFrame:
    """Collapse several sagas into one row per fighter: the saga where they peaked."""
    if d.empty or d["saga"].nunique() <= 1:
        return d
    return d.sort_values(value_col).groupby("character_name", as_index=False).tail(1)

FIGHTER_COLORS = {
    "Goku": "#FF7F0E",
    "Vegeta": "#1F77B4",
    "Gohan": "#9467BD",
    "Piccolo": "#2CA02C",
    "Future Trunks": "#1E90FF",
    "Krillin": "#F59E0B",
    "Tien": "#14B8A6",
    "Yamcha": "#A16207",
    "Android 19": "#6366F1",
    "Dr. Gero": "#EC4899",
    "Android 17": "#17BECF",
    "Android 18": "#E377C2",
    "Android 16": "#8C564B",
    "Imperfect Cell": "#6B8E23",
    "Semi-Perfect Cell": "#808000",
    "Perfect Cell": "#556B2F",
    "Super Buu": "#D62728",
    "Innocent Buu": "#FF9896",
    "Kid Buu": "#C51B7D",
    "Gotenks": "#BCBD22",
    "Vegito": "#FFD700",
    "Dabura": "#EF4444",
    "Shin": "#8B5CF6",
    "Android 16": "#8C564B",
    "King Cold": "#64748B",
    "Frieza": "#A855F7",
    "Cell Jr.": "#22C55E",
    "Mr. Satan": "#F97316",
}

st.set_page_config(
    page_title="Dragon Ball Z: The Complete Power Scale",
    page_icon="⚡",
    layout="wide",
)

_DRAGON_STAR_SVG_URI = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='320' viewBox='0 0 320 320'%3E"
    "%3Cdefs%3E%3CradialGradient id='db' cx='36%25' cy='32%25' r='64%25'%3E"
    "%3Cstop offset='0%25' stop-color='%23fef08a' stop-opacity='0.24'/%3E"
    "%3Cstop offset='45%25' stop-color='%23f97316' stop-opacity='0.18'/%3E"
    "%3Cstop offset='100%25' stop-color='%23c2410c' stop-opacity='0.04'/%3E%3C/radialGradient%3E%3C/defs%3E"
    "%3Ccircle cx='78' cy='78' r='26' fill='url(%23db)' stroke='%23fb923c' stroke-opacity='0.14' stroke-width='1'/%3E"
    "%3Ctext x='78' y='77' text-anchor='middle' font-size='9' fill='%23dc2626' fill-opacity='0.34'%3E%E2%98%85 %E2%98%85%3C/text%3E"
    "%3Ctext x='78' y='87' text-anchor='middle' font-size='9' fill='%23dc2626' fill-opacity='0.34'%3E%E2%98%85 %E2%98%85%3C/text%3E"
    "%3Ccircle cx='244' cy='218' r='18' fill='url(%23db)' stroke='%23fb923c' stroke-opacity='0.12' stroke-width='1'/%3E"
    "%3Ctext x='244' y='221' text-anchor='middle' font-size='8' fill='%23dc2626' fill-opacity='0.28'%3E%E2%98%85%3C/text%3E"
    "%3Ccircle cx='185' cy='52' r='1.6' fill='%23fde047' fill-opacity='0.45'/%3E"
    "%3Ccircle cx='286' cy='96' r='2.1' fill='%23fb923c' fill-opacity='0.40'/%3E"
    "%3Ccircle cx='42' cy='228' r='1.8' fill='%23fde047' fill-opacity='0.35'/%3E"
    "%3Ccircle cx='146' cy='276' r='2.2' fill='%23f97316' fill-opacity='0.35'/%3E"
    "%3C/svg%3E"
)

st.markdown(
    f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Bangers&family=Russo+One&family=Chakra+Petch:wght@600;700&display=swap');
      .stApp {{
        background-color: #070912;
        background-image:
          url("{_DRAGON_STAR_SVG_URI}"),
          radial-gradient(circle at 82% 8%, rgba(249, 115, 22, 0.22) 0%, rgba(245, 158, 11, 0.08) 28%, transparent 56%),
          radial-gradient(circle at 12% 72%, rgba(30, 27, 75, 0.45) 0%, transparent 55%),
          linear-gradient(180deg, #0b0f1e 0%, #060811 100%);
        background-repeat: repeat, no-repeat, no-repeat, no-repeat;
        background-size: 320px 320px, 100% 100%, 100% 100%, 100% 100%;
        color: #f8fafc;
      }}
      section[data-testid="stSidebar"] {{
        background: linear-gradient(180deg, rgba(15, 23, 42, 0.96) 0%, rgba(9, 13, 22, 0.98) 100%);
        border-right: 1px solid rgba(249, 115, 22, 0.38);
      }}
      h1 {{
        font-family: 'Bangers', 'Russo One', sans-serif !important;
        font-size: 2.75rem !important;
        background: linear-gradient(90deg, #fef08a 0%, #f59e0b 46%, #ef4444 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 400 !important;
        letter-spacing: 0.04em;
        filter: drop-shadow(0 2px 10px rgba(249, 115, 22, 0.32));
      }}
      h2, h3 {{
        font-family: 'Russo One', 'Chakra Petch', sans-serif !important;
        color: #fbbf24 !important;
        border-left: 4px solid #f97316;
        padding-left: 10px;
        letter-spacing: 0.015em;
      }}
      div[data-testid="stMetric"] {{
        background: linear-gradient(180deg, rgba(17, 24, 39, 0.92) 0%, rgba(11, 17, 32, 0.95) 100%);
        border: 1px solid rgba(249, 115, 22, 0.42);
        border-radius: 12px;
        padding: 12px 16px;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.42);
      }}
      div[data-testid="stMetricLabel"] {{ color: #e2e8f0 !important; font-weight: 700; }}
      div[data-testid="stMetricValue"] {{ font-family: 'Chakra Petch', sans-serif !important; color: #fbbf24 !important; font-weight: 800; }}
      .stButton > button {{
        background: linear-gradient(180deg, #1e293b 0%, #0f172a 100%);
        color: #fbbf24;
        border: 1px solid rgba(249, 115, 22, 0.48);
        font-weight: 700;
        border-radius: 8px;
      }}
      .stButton > button:hover:not(:disabled) {{
        border-color: #f97316;
        color: #ffffff;
        box-shadow: 0 0 14px rgba(249, 115, 22, 0.42);
      }}
      /* ---- Tabs: one clean segmented control (no stacked borders / sliding underline) ---- */
      .stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] {{
        gap: 6px;
        padding: 6px;
        background: rgba(11, 17, 32, 0.88);
        border: 1px solid rgba(249, 115, 22, 0.28);
        border-radius: 14px;
        width: fit-content;
        max-width: 100%;
        flex-wrap: wrap;
      }}
      .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"],
      .stTabs [role="tablist"]::after, .stTabs [role="tablist"]::before,
      .stTabs [role="tab"]::after, .stTabs [role="tab"]::before {{ display: none !important; }}
      .stTabs [role="tab"], .stTabs [data-baseweb="tab"] {{
        height: auto;
        background: transparent;
        border: none !important;
        border-radius: 10px;
        color: #cbd5e1;
        font-family: 'Chakra Petch', sans-serif;
        font-size: 1rem;
        font-weight: 700;
        padding: 9px 18px;
        transition: background 0.15s ease, color 0.15s ease;
      }}
      .stTabs [role="tab"]:hover {{ background: rgba(249, 115, 22, 0.10); color: #fde68a; }}
      .stTabs [role="tab"]:focus-visible {{ outline: 2px solid #fbbf24; outline-offset: 2px; }}
      .stTabs [aria-selected="true"] {{
        background: linear-gradient(180deg, #f97316 0%, #ea580c 100%) !important;
        color: #0b0f1e !important;
        box-shadow: 0 2px 12px rgba(249, 115, 22, 0.35);
      }}
      .stTabs [role="tabpanel"] {{ padding-top: 1.25rem; }}

      /* ---- Type scale & readability ---- */
      .stApp p, .stApp li, .stMarkdown {{ font-size: 1.02rem; line-height: 1.6; }}
      h3 {{ font-size: 1.4rem !important; margin-top: 0.4rem !important; }}
      div[data-testid="stCaptionContainer"], .stCaption {{ color: #cbd5e1 !important; font-size: 0.95rem !important; }}
      [data-testid="stWidgetLabel"] p {{
        color: #fde68a !important;
        font-size: 0.8rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.08em !important;
        text-transform: uppercase !important;
      }}
      div[data-testid="stCheckbox"] label p, div[role="radiogroup"] label p {{ font-size: 0.95rem !important; color: #e2e8f0 !important; }}

      /* ---- Section blocks: bordered containers become cards ---- */
      div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"]) {{
        background: rgba(11, 17, 32, 0.78);
        border: 1px solid rgba(249, 115, 22, 0.26) !important;
        border-radius: 14px !important;
        box-shadow: 0 6px 24px rgba(0, 0, 0, 0.35);
      }}
      .section-kicker {{
        font-family: 'Chakra Petch', sans-serif; font-size: 0.8rem; font-weight: 700;
        letter-spacing: 0.14em; text-transform: uppercase; color: #f97316; margin: 1.6rem 0 -0.4rem;
      }}
      .record-hero {{ display: flex; gap: 14px; flex-wrap: wrap; margin: 0.5rem 0 1rem; }}
      .record-tile {{
        flex: 1 1 220px; background: rgba(11, 17, 32, 0.85); border: 1px solid rgba(249, 115, 22, 0.32);
        border-radius: 14px; padding: 16px 18px;
      }}
      .record-tile .big {{ font-family: 'Chakra Petch', sans-serif; font-size: 2.1rem; font-weight: 700; color: #fbbf24; line-height: 1.1; }}
      .record-tile .big span {{ font-size: 1.1rem; color: #94a3b8; }}
      .record-tile .lbl {{ font-size: 0.98rem; color: #e2e8f0; margin-top: 4px; }}
      .record-misses {{ margin: 0 0 1.2rem; }}
      .record-misses summary {{ cursor: pointer; color: #fde68a; font-weight: 700; padding: 6px 0; }}
      .record-misses table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; margin-top: 6px; }}
      .record-misses th {{ text-align: left; color: #fde68a; border-bottom: 1px solid rgba(249,115,22,0.35); padding: 6px 8px; }}
      .record-misses td {{ color: #e2e8f0; border-bottom: 1px solid rgba(148,163,184,0.15); padding: 6px 8px; vertical-align: top; }}
      .record-tile .sub {{ font-size: 0.88rem; color: #94a3b8; margin-top: 6px; }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Dragon Ball Z: The Complete Power Scale")
st.caption(
    "Every fighter's power level across all 23 canon sagas, Emperor Pilaf to Kid Buu. "
    "The first 12 sagas use official power readings; the 11 after Frieza are estimated from canon fights, "
    "transformation multipliers and Buu's absorptions."
)

selected_scale = st.sidebar.radio(
    "Display Scale",
    options=["Log10 Power", "Raw Power Level"],
    index=1,
)
# Timeline controls live on the page (not the sidebar, which is collapsed on phones)
timeline_bar = st.container(border=True)
tc1, tc2 = timeline_bar.columns([1.25, 1])
series_scope = tc1.segmented_control(
    "Series",
    options=["Dragon Ball Z", "DB + DBZ"],
    default="Dragon Ball Z",
    key="series_scope",
    help="Dragon Ball adds Son Goku's Boyhood, Red Ribbon Army and Piccolo arcs.",
) or "Dragon Ball Z"
timeline_detail = tc2.segmented_control(
    "Detail",
    options=["Major arcs", "Every saga"],
    default="Major arcs",
    key="timeline_detail",
    help="Major arcs fold each arc's sagas together; Every saga unfolds all of them. "
         "In Major arcs you can still unfold single arcs on the chart and pick a saga in each ladder.",
) or "Major arcs"
by_arc = timeline_detail == "Major arcs"
active_arcs = [a for a in ARC_GROUPS if series_scope != "Dragon Ball Z" or a[1] == "Dragon Ball Z"]
visible_sagas = [s for _, _, sagas in active_arcs for s in sagas]
arc_names = [a for a, _, _ in active_arcs]


@st.cache_data
def load_predictions(mtime: float) -> pd.DataFrame:
    df = pd.read_csv(GOLD_PATH).sort_values("saga_index").copy()
    df["display_log10"] = df["log10_power"].fillna(df["log10_power_pred"])
    df["display_base_log10"] = df["base_log10_power"].fillna(df["log10_base_pred"])
    df["data_source"] = df["log10_power"].notna().map({True: "Canonical", False: "Extrapolated"})
    return df


@st.cache_data
def load_form_levels(mtime: float) -> pd.DataFrame:
    return pd.read_csv(FORMS_PATH).sort_values(["saga_index", "log10_power"], ascending=[True, False]).copy()


@st.cache_data
def load_battles(mtime: float) -> pd.DataFrame:
    with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
        return con.execute("SELECT * FROM main.stg_battles").df()


def format_power(n: float) -> str:
    if pd.isna(n):
        return "—"
    for unit in ["", "K", "M", "B", "T", "Qa"]:
        if abs(n) < 1000:
            return f"{n:,.1f}{unit}"
        n /= 1000
    return f"{n:,.1f}Qi"


def format_power_parts(n: float) -> tuple[str, str]:
    """Return compact numeric value and full unit word for pillar callouts."""
    if pd.isna(n):
        return "—", ""
    units = ["", "Thousand", "Million", "Billion", "Trillion", "Quadrillion", "Quintillion"]
    val = float(n)
    for unit in units[:-1]:
        if abs(val) < 1000:
            num_str = f"{val:,.0f}" if abs(val) >= 100 or unit == "" else f"{val:,.1f}".rstrip("0").rstrip(".")
            return num_str, unit
        val /= 1000.0
    num_str = f"{val:,.0f}" if abs(val) >= 100 else f"{val:,.1f}".rstrip("0").rstrip(".")
    return num_str, units[-1]


@st.cache_data
def load_portrait_b64_map(cache_sig: float) -> dict[str, str]:
    """Load bundled Wiki character PNGs as base64 data URIs, prioritizing transparent full-body renders."""
    _ = cache_sig
    b64_map: dict[str, str] = {}
    for folder in (PORTRAITS_DIR, BODIES_DIR):
        if folder.exists():
            for png_path in folder.glob("*.png"):
                b64_map[png_path.stem] = "data:image/png;base64," + base64.b64encode(png_path.read_bytes()).decode("ascii")
    return b64_map


def _fighter_slug(name: str) -> str:
    return name.lower().replace(".", "").replace("'", "").replace("-", "_").replace(" ", "_")


def _portrait_for_row(fighter: str, saga_index: int, form_name: str, portraits: dict[str, str]) -> str | None:
    """Resolve the era- and form-accurate portrait data URI, falling back to base fighter slug."""
    f_low = str(form_name or "").lower()
    candidates: list[str] = []
    if fighter == "Frieza":
        if "mecha" in f_low or saga_index == 13:
            candidates.extend(["frieza_mecha", "frieza_final"])
        elif "100%" in f_low:
            candidates.extend(["frieza_full_power", "frieza_final"])
        elif "final" in f_low or (saga_index == 12 and "first" not in f_low and "second" not in f_low and "third" not in f_low):
            candidates.append("frieza_final")
        elif "third" in f_low:
            candidates.append("frieza_third")
        elif "second" in f_low:
            candidates.append("frieza_second")
        else:
            candidates.append("frieza_first")
    elif fighter == "Perfect Cell":
        if "super perfect" in f_low:
            candidates.extend(["super_perfect_cell", "perfect_cell"])
        else:
            candidates.append("perfect_cell")
    elif fighter == "Goku":
        if saga_index <= 6:
            candidates.append("goku_kid")
        elif saga_index == 7:
            candidates.extend(["goku_teen", "goku_kid", "goku"])
        elif "super saiyan 3" in f_low:
            candidates.extend(["goku_ssj3", "goku_ssj2", "goku_ssj"])
        elif "super saiyan 2" in f_low:
            candidates.extend(["goku_ssj2", "goku_ssj"])
        elif "super saiyan" in f_low:
            candidates.append("goku_ssj")
    elif fighter == "Krillin" and saga_index <= 7:
        candidates.extend(["krillin_kid", "krillin"])
    elif fighter == "Yamcha" and saga_index <= 4:
        candidates.extend(["yamcha_db", "yamcha"])  # long-haired desert bandit (Pilaf -> Baba)
    elif fighter == "Tien" and saga_index <= 7:
        candidates.extend(["tien_og", "tien"])
    elif fighter == "Chiaotzu" and saga_index <= 7:
        candidates.extend(["chiaotzu_og", "chiaotzu"])
    elif fighter == "Chi-Chi":
        if saga_index <= 4:
            candidates.extend(["chichi_kid", "chi_chi"])
        elif saga_index == 7:
            candidates.extend(["chichi_og", "chi_chi"])
    elif fighter == "Piccolo" and saga_index == 7:
        candidates.extend(["piccolo_og", "piccolo"])
    elif fighter == "King Piccolo":
        if "elder" in f_low or "old" in f_low:
            candidates.extend(["king_piccolo_elder", "king_piccolo"])
        elif "young" in f_low:
            candidates.extend(["king_piccolo_young", "king_piccolo"])
        else:
            candidates.extend(["king_piccolo", "king_piccolo_young", "king_piccolo_elder"])
    elif fighter == "Master Roshi" and ("jackie" in f_low or saga_index in (2, 5)):
        candidates.extend(["jackie_chun", "master_roshi"])
    elif fighter == "Gohan":
        if "ultimate" in f_low or saga_index >= 22:
            candidates.append("gohan_ultimate")
        elif saga_index == 17 and ("ssj2" in f_low or "super saiyan 2" in f_low or "father-son" in f_low):
            candidates.extend(["gohan_ssj2", "gohan_ssj"])
        elif 16 <= saga_index <= 17 and ("ssj" in f_low or "super saiyan" in f_low):
            candidates.append("gohan_ssj")
        elif 14 <= saga_index <= 17:
            candidates.append("gohan_teen")  # pre-teen Gohan (Androids -> Cell Games), never the adult render
        elif saga_index <= 13:
            candidates.append("gohan_kid")
        elif saga_index == 18:
            candidates.append("gohan_saiyaman")  # Great Saiyaman costume belongs to the Great Saiyaman Saga only
        elif 19 <= saga_index <= 21:
            # World Tournament / Babidi / Majin Buu: adult Gohan fights as himself (e.g. SSJ2 vs Dabura)
            if "super saiyan 2" in f_low or "ssj2" in f_low:
                candidates.append("gohan_adult_ssj2")
            elif "super saiyan" in f_low or "ssj" in f_low:
                candidates.append("gohan_adult_ssj")
            candidates.append("gohan_adult")
    elif fighter == "Vegeta":
        if saga_index <= 13:
            candidates.append("vegeta_saiyan")
        elif saga_index in (20, 21):
            candidates.extend(["vegeta_majin", "vegeta_ssj"])
        elif "super saiyan" in f_low:
            candidates.append("vegeta_ssj")
    elif fighter == "Future Trunks" and saga_index >= 16:
        candidates.append("future_trunks_armor")
    elif fighter == "Goten":
        if "super saiyan" in f_low:
            candidates.append("goten_ssj")
        candidates.append("goten")
    elif fighter == "Super Buu":
        if "buuhan" in f_low or "gohan absorbed" in f_low:
            candidates.append("buuhan")
        elif "buutenks" in f_low or "gotenks absorbed" in f_low:
            candidates.append("buutenks")
    elif fighter == "Gotenks":
        if "super saiyan 3" in f_low:
            candidates.extend(["gotenks_ssj3", "gotenks_ssj"])
        elif "super saiyan" in f_low:
            candidates.append("gotenks_ssj")
    elif fighter == "Vegito" and ("super" in f_low or "ssj" in f_low):
        candidates.append("vegito_ssj")
    elif fighter == "Zarbon" and "monster" in f_low:
        candidates.append("zarbon_monster")

    candidates.append(_fighter_slug(fighter))
    for key in candidates:
        if key in portraits:
            return portraits[key]
    return None


def _nice_linear_ceiling(max_val: float) -> float:
    """Choose a clean Y-axis ceiling (1, 2, 2.5, 4, 5, 8, 10 * 10^k) above max_val."""
    if max_val <= 0:
        return 10.0
    exp = math.floor(math.log10(max_val))
    base = 10 ** exp
    scaled = max_val / base
    for mult in (1.2, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0):
        if mult >= scaled * 1.04:
            return mult * base
    return 12.0 * base


def _pillar_gradient_stops(rank_ratio: float, fighter_color: str) -> tuple[str, str, str]:
    """Blend cool-to-warm multi-stop vertical gradient by rank tier, tinted by fighter identity."""
    if rank_ratio >= 0.85:
        return ("#ffffff", "#fecaca", "#ef4444")  # Crimson-rose crown (Beast/Top #1 feel)
    if rank_ratio >= 0.65:
        return ("#fff7ed", "#fed7aa", "#fb923c")  # Warm peach-amber (#2 feel)
    if rank_ratio >= 0.45:
        return ("#ef4444", "#f97316", "#84cc16")  # Fiery red -> orange -> lime-olive
    if rank_ratio >= 0.25:
        return ("#f59e0b", "#10b981", "#0284c7")  # Amber -> emerald -> sapphire
    return (fighter_color, fighter_color, "#334155")


def _render_pillar_chart(
    df: pd.DataFrame,
    title_text: str,
    metric_title: str,
    use_log_scale: bool,
    global_peak: float | None = None,
    total_count: int | None = None,
    outlier_note: str = "",
    preserve_order: bool = False,
    compact_width: bool = False,
) -> None:
    """Render a left-to-right vertical gradient pillar chart (<=5 bars/page, large DBZ portraits)."""
    if preserve_order:
        work = df.reset_index(drop=True)
    else:
        work = df.sort_values("val_raw", ascending=True).reset_index(drop=True)
    n = len(work)
    if n == 0:
        st.info("No fighters match the current filter.")
        return

    page_peak = float(work["val_raw"].max())
    peak_ref = float(global_peak) if global_peak and global_peak > 0 else page_peak
    min_val = float(work["val_raw"].min())
    total_entries = int(total_count) if total_count else n

    # Generous 5-column spacing for big transparent full-body DBZ renders standing over gradient pillars
    left_pad = 86
    right_pad = 24
    top_pad = 196 if not compact_width else 168
    bottom_pad = 112
    plot_h = 305 if not compact_width else 275
    target_w = 660 if compact_width else 960
    col_step = max(130, min(204, int(target_w / max(n, 1))))
    chart_w = max(580 if compact_width else 780, left_pad + right_pad + n * col_step)
    chart_h = top_pad + plot_h + bottom_pad
    bar_w = max(72, min(116, int(col_step * 0.62)))
    png_paths = [
        p for d in (PORTRAITS_DIR, BODIES_DIR) if d.exists() for p in d.glob("*.png")
    ]
    asset_sig = sum(p.stat().st_mtime for p in png_paths)
    portraits = load_portrait_b64_map(asset_sig)

    # Build gridlines & height mapper against the visible page ceiling
    if use_log_scale:
        y_min_exp = math.floor(max(0.0, math.log10(max(min_val, 1.0))) - 0.35)
        y_max_exp = math.ceil(math.log10(max(page_peak, 10.0)) + 0.35)
        if y_max_exp <= y_min_exp:
            y_max_exp = y_min_exp + 2
        span = y_max_exp - y_min_exp
        step_exp = max(1, math.ceil(span / 4))
        tick_exps = list(range(y_min_exp, y_max_exp + 1, step_exp))
        if tick_exps[-1] < y_max_exp:
            tick_exps.append(y_max_exp)
        ticks = []
        for e in tick_exps:
            frac = (e - y_min_exp) / (tick_exps[-1] - y_min_exp)
            val_num, val_unit = format_power_parts(10 ** e)
            ticks.append((frac, val_num, val_unit))
        top_exp = tick_exps[-1]

        def height_px(raw_v: float) -> float:
            lv = math.log10(max(raw_v, 1.0))
            frac = max(0.02, min(1.0, (lv - y_min_exp) / max(top_exp - y_min_exp, 1e-6)))
            return frac * plot_h
    else:
        ceil_val = _nice_linear_ceiling(page_peak)
        ticks = []
        for frac in (0.125, 0.25, 0.5, 1.0):
            tv = ceil_val * frac
            val_num, val_unit = format_power_parts(tv)
            ticks.append((frac, val_num, val_unit))

        def height_px(raw_v: float) -> float:
            return max(0.0, min(1.0, raw_v / ceil_val)) * plot_h

    svg_defs = []
    grid_svg = []
    bars_svg = []

    base_y = top_pad + plot_h

    # Gridlines + Y-axis labels (high-contrast DBZ Scouter palette)
    for frac, t_num, t_unit in ticks:
        y = base_y - frac * plot_h
        grid_svg.append(
            f'<line x1="{left_pad}" y1="{y:.1f}" x2="{chart_w - right_pad}" y2="{y:.1f}" '
            f'stroke="#334155" stroke-dasharray="4 4" stroke-width="1.2" />'
            f'<text x="{left_pad - 14}" y="{y - 3:.1f}" text-anchor="end" '
            f'font-size="12" font-weight="800" fill="#fbbf24">{html.escape(t_num)}</text>'
            f'<text x="{left_pad - 14}" y="{y + 11:.1f}" text-anchor="end" '
            f'font-size="10.5" font-weight="700" fill="#94a3b8">{html.escape(t_unit)}</text>'
        )

    # Strong golden-amber baseline axis
    grid_svg.append(
        f'<line x1="{left_pad}" y1="{base_y:.1f}" x2="{chart_w - right_pad}" y2="{base_y:.1f}" '
        f'stroke="#f59e0b" stroke-width="2.4" />'
    )

    for idx, row in work.iterrows():
        raw_v = float(row["val_raw"])
        base_raw = float(10 ** row["display_base_log10"])
        fighter = str(row["character_name"])
        saga_idx = int(row.get("saga_index", 1))
        form_label = str(row["form_shown"])
        rank_num = int(row.get("global_rank", idx + 1))
        rank_ratio = (total_entries - rank_num + 1) / max(total_entries, 1)
        f_color = FIGHTER_COLORS.get(fighter, "#3b82f6")
        stop_top, stop_mid, stop_bot = _pillar_gradient_stops(rank_ratio, f_color)

        grad_id = f"pg_{idx}"
        svg_defs.append(
            f'<linearGradient id="{grad_id}" x1="0%" y1="0%" x2="0%" y2="100%">'
            f'<stop offset="0%" stop-color="{stop_top}" />'
            f'<stop offset="48%" stop-color="{stop_mid}" />'
            f'<stop offset="100%" stop-color="{stop_bot}" />'
            f"</linearGradient>"
        )

        cx = left_pad + idx * col_step + col_step / 2.0
        bx = cx - bar_w / 2.0
        h = height_px(raw_v)
        val_num, val_unit = format_power_parts(raw_v)
        compact_str = format_power(raw_v)
        src_label = str(row.get("data_source", "Extrapolated"))
        ratio_str = f"{raw_v / peak_ref * 100:.2f}%" if raw_v < peak_ref else "100% (#1)"
        mult_vs_top = f"{peak_ref / raw_v:,.1f}x below #1" if raw_v < peak_ref else "Subarc Leader"

        tooltip_attrs = (
            f'data-fighter="{html.escape(fighter)}" '
            f'data-form="{html.escape(form_label)}" '
            f'data-power="{html.escape(compact_str)} ({html.escape((val_num + " " + val_unit).strip())})" '
            f'data-base="{html.escape(format_power(base_raw))}" '
            f'data-rank="#{rank_num} of {total_entries}" '
            f'data-gap="{html.escape(ratio_str)} · {html.escape(mult_vs_top)} · {html.escape(src_label)}"'
        )

        bars_svg.append(f'<g class="pillar-col" {tooltip_attrs}>')
        img_uri = _portrait_for_row(fighter, saga_idx, form_label, portraits)
        body_w = bar_w * (1.42 if not compact_width else 1.28)
        body_h = 180 if not compact_width else 148
        entry_type = str(row.get("entry_type", "Form"))
        is_atk = entry_type == "Signature Attack"
        frame_stroke = "#f59e0b" if is_atk else f_color

        # 1) Draw gradient pillar or colored baseline pedestal first so transparent body renders stand over it
        if h >= 58:
            by = base_y - h
            bars_svg.append(
                f'<rect class="pillar-rect" x="{bx:.1f}" y="{by:.1f}" width="{bar_w}" height="{h:.1f}" '
                f'rx="5" fill="url(#{grad_id})" stroke="#fbbf24" stroke-opacity="0.50" stroke-width="1.6" />'
            )
            body_bottom = by + min(28.0, h * 0.22)
        else:
            ped_h = 22
            ped_y = base_y - ped_h
            bar_top_y = base_y - max(h, ped_h) if h >= 3 else ped_y
            bars_svg.append(
                f'<rect class="pillar-rect" x="{bx:.1f}" y="{bar_top_y:.1f}" width="{bar_w}" '
                f'height="{max(h, ped_h) if h >= 3 else ped_h:.1f}" rx="3" fill="{"url(#" + grad_id + ")" if h >= 3 else f_color}" '
                f'stroke="#fbbf24" stroke-opacity="0.48" stroke-width="1.4" />'
            )
            body_bottom = bar_top_y + 8.0

        # 2) Transparent full-body official artwork standing over / atop the pillar
        img_x = cx - body_w / 2.0
        img_y = max(12.0, body_bottom - body_h)
        if img_uri:
            bars_svg.append(
                f'<image class="body-render" href="{img_uri}" x="{img_x:.1f}" y="{img_y:.1f}" '
                f'width="{body_w:.1f}" height="{body_h:.1f}" preserveAspectRatio="xMidYMax meet" />'
            )
        else:
            initials = "".join(p[0] for p in fighter.split()[:2]).upper()
            r_fb = 30.0
            cy_fb = max(r_fb + 16.0, body_bottom - r_fb - 6.0)
            bars_svg.append(
                f'<circle cx="{cx:.1f}" cy="{cy_fb:.1f}" r="{r_fb:.1f}" fill="{f_color}" stroke="{frame_stroke}" stroke-width="2.6" />'
                f'<text x="{cx:.1f}" y="{cy_fb + 7:.1f}" text-anchor="middle" font-size="20" font-weight="900" fill="#ffffff">{html.escape(initials)}</text>'
            )

        # 3) Draw high-contrast power value AFTER body render so boots never obscure the power readout
        if h >= 58:
            label_cy = max(body_bottom + 24.0, by + h * 0.58)
            if val_unit:
                bars_svg.append(
                    f'<text x="{cx:.1f}" y="{label_cy - 3:.1f}" text-anchor="middle" '
                    f'font-size="22" font-weight="900" fill="#ffffff" stroke="#090d16" stroke-width="4.2" '
                    f'paint-order="stroke">{html.escape(val_num)}</text>'
                    f'<text x="{cx:.1f}" y="{label_cy + 15:.1f}" text-anchor="middle" '
                    f'font-size="11.5" font-weight="800" fill="#fef08a" stroke="#090d16" stroke-width="3.2" '
                    f'paint-order="stroke">{html.escape(val_unit)}</text>'
                )
            else:
                bars_svg.append(
                    f'<text x="{cx:.1f}" y="{label_cy + 5:.1f}" text-anchor="middle" '
                    f'font-size="20" font-weight="900" fill="#ffffff" stroke="#090d16" stroke-width="4.0" '
                    f'paint-order="stroke">{html.escape(val_num)}</text>'
                )
        else:
            ped_y = base_y - 22
            bars_svg.append(
                f'<text x="{cx:.1f}" y="{ped_y + 15:.1f}" text-anchor="middle" '
                f'font-size="11" font-weight="800" fill="#ffffff" stroke="#090d16" stroke-width="2.8" '
                f'paint-order="stroke">{html.escape(compact_str)}</text>'
            )

        # 4) Compact rank pill perched neatly at the upper-right of each pillar lane
        rank_x = cx + bar_w * 0.24
        rank_y = max(8.0, img_y + 4.0)
        bars_svg.append(
            f'<rect x="{rank_x:.1f}" y="{rank_y:.1f}" width="32" height="18" rx="9" fill="#090d16" stroke="#fbbf24" stroke-width="1.3" />'
            f'<text x="{rank_x + 16:.1f}" y="{rank_y + 12.5:.1f}" text-anchor="middle" '
            f'font-size="10.5" font-weight="800" fill="#fbbf24">#{rank_num}</text>'
        )

        # Fighter name + non-overlapping Form/Attack pill below baseline (DBZ dark styling)
        badge_map = {
            "Base / Signature Form": "Base",
            "Post-Time Chamber": "Post-HTC",
            "Super Vegito (SSJ)": "Super Vegito",
            "Super Namekian": "Namekian",
            "Super Saiyan": "SSJ",
            "Super Saiyan (Pre-Majin)": "SSJ (Pre-Majin)",
            "SSJ2 (Pre-Majin)": "SSJ2 (Pre-Majin)",
            "Super Saiyan 2": "SSJ2",
            "Super Saiyan 3": "SSJ3",
            "Full Power SSJ": "FP SSJ",
            "Injured SSJ2 (One-Arm)": "Injured SSJ2",
            "Injured SSJ2": "Injured SSJ2",
            "SSJ2 (Healthy Peak)": "SSJ2 Healthy",
            "Father-Son Kamehameha": "⚡ Father-Son Beam",
            "Instant Kamehameha": "⚡ Instant KHH",
            "Kaioken x4 Kamehameha": "⚡ KKx4 KHH",
            "Special Beam Cannon": "⚡ Special Beam",
            "Super Spirit Bomb": "⚡ Super Spirit Bomb",
            "Large Spirit Bomb": "⚡ Spirit Bomb",
            "Final Atonement": "⚡ Final Atonement",
            "Big Bang Attack": "⚡ Big Bang",
            "Light Grenade": "⚡ Light Grenade",
            "Final Flash": "⚡ Final Flash",
            "Neo Tri-Beam": "⚡ Neo Tri-Beam",
            "One-Arm Tri-Beam": "⚡ Tri-Beam",
            "Enraged Headbutt": "⚡ Enraged Rage",
            "Buutenks (Gotenks Absorbed)": "Buutenks",
            "Buuhan (Gohan Absorbed)": "Buuhan",
            "Super Buu (Base)": "Super Buu",
            "Super Saiyan (Grade 2/3)": "SSJ Gr 2/3",
            "Super Saiyan (Grade 2)": "SSJ Grade 2",
            "Super Saiyan (Grade 3)": "SSJ Grade 3",
            "Final Form (100%)": "Final 100%",
            "Final Form (50%)": "Final 50%",
            "Super Perfect (Post-Self-Destruct Zenkai)": "Super Perfect",
            "Perfect (Full Power, Pre-Zenkai)": "Full Power",
            "Perfect (Holding Back vs. Goku)": "vs Goku (Holding Back)",
            "Super Perfect Form": "Super Perfect",
            "Perfect Form (vs Goku)": "vs Goku",
            "Fused with Kami": "w/ Kami",
            "Fused with Nail": "w/ Nail",
            "Millions Absorbed": "Millions Absorbed",
            "Post-Recoome Zenkai": "Zenkai",
        }
        badge_text = badge_map.get(form_label, form_label)
        if is_atk and not badge_text.startswith("⚡"):
            badge_text = "⚡ " + badge_text
        max_chars = 19 if not compact_width else 15
        short_form = badge_text if len(badge_text) <= max_chars else badge_text[: max_chars - 2] + ".."
        sub_label = str(row.get("sub_caption", ratio_str))
        if fighter == "Semi-Perfect Cell" and "Extrapolated" not in sub_label:
            sub_label = f"{sub_label} · Extrapolated"
        short_fighter = fighter if len(fighter) <= 16 else fighter[:14] + ".."
        pill_w = min(col_step - 10, max(bar_w + 10, len(short_form) * 6.8 + 18))
        pill_fill = "#7c2d12" if is_atk else f"{f_color}28"
        pill_stroke = "#f59e0b" if is_atk else f_color
        pill_txt = "#fde68a" if is_atk else "#f8fafc"
        bars_svg.append(
            f'<text x="{cx:.1f}" y="{base_y + 23:.1f}" text-anchor="middle" '
            f'font-size="13.5" font-weight="800" fill="#f8fafc">{html.escape(short_fighter)}</text>'
            f'<rect x="{cx - pill_w / 2:.1f}" y="{base_y + 31:.1f}" width="{pill_w:.1f}" height="20" '
            f'rx="10" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="1.2" />'
            f'<text x="{cx:.1f}" y="{base_y + 44.5:.1f}" text-anchor="middle" '
            f'font-size="10" font-weight="700" fill="{pill_txt}">{html.escape(short_form)}</text>'
            f'<text x="{cx:.1f}" y="{base_y + 66:.1f}" text-anchor="middle" '
            f'font-size="9.8" font-weight="600" fill="#94a3b8">{html.escape(sub_label)}</text>'
        )
        bars_svg.append("</g>")

    scale_badge = "Log10 Tier Comparison" if use_log_scale else "Linear Magnitude (True Scale)"
    outlier_html = f'<span class="pill-warn">{html.escape(outlier_note)}</span>' if outlier_note else ""

    doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=Bangers&family=Russo+One&family=Chakra+Petch:wght@600;700&display=swap');
  * {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  body {{ margin: 0; padding: 0; background: transparent; }}
  .card {{
    position: relative;
    background-color: #0b101d;
    background-image:
      url("{_DRAGON_STAR_SVG_URI}"),
      radial-gradient(circle at top right, rgba(249, 115, 22, 0.16), transparent 52%),
      linear-gradient(180deg, #111827 0%, #090d16 100%);
    background-repeat: repeat, no-repeat, no-repeat;
    background-size: 320px 320px, 100% 100%, 100% 100%;
    border: 1.5px solid rgba(249, 115, 22, 0.48);
    border-radius: 16px;
    padding: 16px 14px 10px 14px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.55), 0 0 22px rgba(249, 115, 22, 0.12);
  }}
  .body-render {{
    filter: drop-shadow(0 6px 10px rgba(0, 0, 0, 0.68)) drop-shadow(0 0 8px rgba(251, 191, 36, 0.25));
    transition: transform 0.16s ease, filter 0.16s ease;
  }}
  .pillar-col:hover .body-render {{
    filter: drop-shadow(0 8px 14px rgba(0, 0, 0, 0.78)) drop-shadow(0 0 14px rgba(249, 115, 22, 0.58));
  }}
  .hdr {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 4px;
    padding: 0 8px;
  }}
  .title {{
    font-family: 'Russo One', 'Chakra Petch', sans-serif;
    font-size: 19px;
    font-weight: 700;
    color: #fbbf24;
    border-bottom: 2.5px solid #f97316;
    padding-bottom: 2px;
    letter-spacing: 0.02em;
  }}
  .badges {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
  .pill {{
    background: #1e293b;
    color: #fbbf24;
    border: 1px solid rgba(245, 158, 11, 0.38);
    font-size: 11px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 999px;
  }}
  .pill-warn {{
    background: #fef3c7;
    color: #92400e;
    border: 1px solid #f59e0b;
    font-size: 11px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 999px;
  }}
  .scroll-wrap {{ overflow-x: auto; }}
  svg {{ display: block; margin: 0 auto; max-width: 100%; height: auto; }}
  .pillar-col {{ cursor: pointer; transition: opacity 0.14s ease; }}
  .pillar-col:hover .pillar-rect {{ filter: brightness(1.07); stroke-width: 2.2; }}
  #tip {{
    position: fixed;
    pointer-events: none;
    display: none;
    background: rgba(15, 23, 42, 0.96);
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 12px;
    line-height: 1.45;
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.28);
    z-index: 9999;
    min-width: 210px;
  }}
  .tip-head {{ font-weight: 800; font-size: 13.5px; color: #fbbf24; margin-bottom: 4px; }}
  .tip-row {{ display: flex; justify-content: space-between; gap: 14px; }}
  .tip-k {{ color: #94a3b8; }}
  .tip-v {{ font-weight: 700; color: #f8fafc; text-align: right; }}
</style>
</head>
<body>
<div class="card">
  <div class="hdr">
    <div class="title">{html.escape(title_text)}: {html.escape(metric_title)}</div>
    <div class="badges">
      <span class="pill">{html.escape(scale_badge)}</span>
      {outlier_html}
    </div>
  </div>
  <div class="scroll-wrap">
    <svg viewBox="0 0 {chart_w} {chart_h}" width="{chart_w}" height="{chart_h}" xmlns="http://www.w3.org/2000/svg">
      <defs>{"".join(svg_defs)}</defs>
      {"".join(grid_svg)}
      {"".join(bars_svg)}
    </svg>
  </div>
</div>
<div id="tip"></div>
<script>
  const tip = document.getElementById("tip");
  document.querySelectorAll(".pillar-col").forEach((col) => {{
    col.addEventListener("mouseenter", () => {{
      tip.innerHTML =
        `<div class="tip-head">${{col.dataset.fighter}} (${{col.dataset.rank}})</div>` +
        `<div class="tip-row"><span class="tip-k">Form</span><span class="tip-v">${{col.dataset.form}}</span></div>` +
        `<div class="tip-row"><span class="tip-k">Power</span><span class="tip-v">${{col.dataset.power}}</span></div>` +
        `<div class="tip-row"><span class="tip-k">Base (1x)</span><span class="tip-v">${{col.dataset.base}}</span></div>` +
        `<div class="tip-row"><span class="tip-k">Tier Gap</span><span class="tip-v">${{col.dataset.gap}}</span></div>`;
      tip.style.display = "block";
    }});
    col.addEventListener("mousemove", (e) => {{
      const x = Math.min(window.innerWidth - 235, e.clientX + 14);
      const y = Math.max(8, Math.min(window.innerHeight - 130, e.clientY - 24));
      tip.style.left = x + "px";
      tip.style.top = y + "px";
    }});
    col.addEventListener("mouseleave", () => {{
      tip.style.display = "none";
    }});
  }});
  // The SVG shrinks on narrow screens; shrink the iframe with it so no empty gap is left below
  function fitFrame() {{
    try {{
      if (window.frameElement) window.frameElement.style.height = (document.body.scrollHeight + 8) + "px";
    }} catch (e) {{}}
  }}
  window.addEventListener("load", fitFrame);
  window.addEventListener("resize", fitFrame);
  setTimeout(fitFrame, 60);
</script>
</body>
</html>"""

    components.html(doc, height=chart_h + 76, scrolling=False)


def _render_paginated_ladder(
    df: pd.DataFrame,
    title_text: str,
    metric_title: str,
    use_log_scale: bool,
    hide_top_outlier: bool,
    sort_mode: str,
    state_key: str,
    compact_width: bool = False,
) -> None:
    """Render a 5-bar paginated DBZ pillar chart where Prev = Lower/Earlier and Next = Higher/Later."""
    if df.empty:
        st.info("No entries match the current ladder filters.")
        return

    ranked = df.sort_values("val_raw", ascending=False).reset_index(drop=True)
    global_peak = float(ranked["val_raw"].iloc[0])
    outlier_note = ""
    if hide_top_outlier and len(ranked) > 3:
        top_row = ranked.iloc[0]
        outlier_note = (
            f"Focused below #1: {top_row['character_name']} "
            f"({format_power(top_row['val_raw'])} · {top_row['form_shown']})"
        )
        ranked = ranked.iloc[1:].reset_index(drop=True)
        ranked["global_rank"] = range(2, len(ranked) + 2)
    else:
        ranked["global_rank"] = range(1, len(ranked) + 1)

    if sort_mode == "chronological":
        sort_cols = [c for c in ("saga_index", "stage_order", "val_raw") if c in ranked.columns]
        ordered = ranked.sort_values(sort_cols, ascending=True).reset_index(drop=True)
        default_page = 0
        prev_lbl = "◀ Prev 5" if compact_width else "◀ Prev 5 (Earlier)"
        next_lbl = "Next 5 ▶" if compact_width else "Next 5 (Later) ▶"
        preserve_order = True
    else:
        ordered = ranked.sort_values("val_raw", ascending=True).reset_index(drop=True)
        total_pages_tmp = max(1, math.ceil(len(ordered) / 5))
        default_page = total_pages_tmp - 1  # Start at Strongest 5 (#5 -> #1) so Prev = Lower
        prev_lbl = "◀ Prev 5" if compact_width else "◀ Prev 5 (Lower)"
        next_lbl = "Next 5 ▶" if compact_width else "Next 5 (Higher) ▶"
        preserve_order = False

    total_entries = len(ordered)
    page_size = 5
    total_pages = max(1, math.ceil(total_entries / page_size))

    sig_val = (title_text, metric_title, sort_mode, total_entries, round(global_peak, 2), hide_top_outlier)
    if st.session_state.get(f"{state_key}_sig") != sig_val:
        st.session_state[f"{state_key}_sig"] = sig_val
        st.session_state[f"{state_key}_page"] = default_page

    cur_page = min(max(0, int(st.session_state.get(f"{state_key}_page", default_page))), total_pages - 1)
    if sort_mode == "ranked":
        # Anchor slices from the top so Strongest Page (total_pages - 1) always shows full 5 entries [#5..#1]
        from_top = total_pages - 1 - cur_page
        end_i = max(0, total_entries - from_top * page_size)
        start_i = max(0, end_i - page_size)
    else:
        start_i = cur_page * page_size
        end_i = min(start_i + page_size, total_entries)

    page_df = ordered.iloc[start_i:end_i].copy()

    if total_entries > page_size:
        p_prev, p_info, p_next = st.columns([1.4, 2.6, 1.4])
        if p_prev.button(prev_lbl, key=f"{state_key}_prev", disabled=(cur_page <= 0), use_container_width=True):
            st.session_state[f"{state_key}_page"] = max(0, cur_page - 1)
            st.rerun()
        if sort_mode == "ranked":
            rank_lo = int(page_df["global_rank"].min())
            rank_hi = int(page_df["global_rank"].max())
            span_txt = f"Ranks #{rank_lo}–#{rank_hi} of {total_entries} (Page {cur_page + 1}/{total_pages})"
        else:
            span_txt = f"Steps {start_i + 1}–{end_i} of {total_entries} (Page {cur_page + 1}/{total_pages})"
        p_info.markdown(
            f"<div style='text-align:center; padding-top:6px; font-weight:700; color:#fbbf24;'>{span_txt}</div>",
            unsafe_allow_html=True,
        )
        if p_next.button(next_lbl, key=f"{state_key}_next", disabled=(cur_page >= total_pages - 1), use_container_width=True):
            st.session_state[f"{state_key}_page"] = min(total_pages - 1, cur_page + 1)
            st.rerun()

    _render_pillar_chart(
        df=page_df,
        title_text=title_text,
        metric_title=metric_title,
        use_log_scale=use_log_scale,
        global_peak=global_peak,
        total_count=total_entries + (1 if outlier_note else 0),
        outlier_note=outlier_note,
        preserve_order=preserve_order,
        compact_width=compact_width,
    )


preds_df = load_predictions(GOLD_PATH.stat().st_mtime)
forms_df = load_form_levels(FORMS_PATH.stat().st_mtime)
battles_df = load_battles(DUCKDB_PATH.stat().st_mtime)

all_fighters = sorted(preds_df["character_name"].unique())
# Dynamically auto-select the top 5 strongest Z-Fighters for clean, uncluttered line comparison
z_peak_order = (
    preds_df[preds_df["character_name"].isin(Z_FIGHTERS)]
    .groupby("character_name")["display_log10"]
    .max()
    .sort_values(ascending=False)
    .index.tolist()
)
top5_zfighters = z_peak_order[:5]
selected_fighters = st.sidebar.multiselect(
    "Line Chart Fighters (Max 5)",
    options=all_fighters,
    default=top5_zfighters,
    max_selections=5,
    help="Auto-selects the 5 strongest Z-Fighters for clean progression readability; pick up to 5 fighters.",
)

plot_df = preds_df[preds_df["character_name"].isin(selected_fighters)].copy()
peak_form_lookup = forms_df[forms_df["is_peak_form"]].drop_duplicates(["character_name", "saga_index"]).set_index(["character_name", "saga_index"])
plot_df["true_peak_log10"] = [
    float(peak_form_lookup.loc[(c, int(si)), "log10_power"]) if (c, int(si)) in peak_form_lookup.index else float(lp)
    for c, si, lp in zip(plot_df["character_name"], plot_df["saga_index"], plot_df["display_log10"])
]
plot_df["true_peak_form"] = [
    str(peak_form_lookup.loc[(c, int(si)), "form_name"]) if (c, int(si)) in peak_form_lookup.index else str(fl)
    for c, si, fl in zip(plot_df["character_name"], plot_df["saga_index"], plot_df["peak_form_label"])
]
plot_df["peak_fmt"] = (10 ** plot_df["true_peak_log10"]).apply(format_power)
plot_df["base_fmt"] = (10 ** plot_df["display_base_log10"]).apply(format_power)
plot_df["low_90"] = (10 ** plot_df["log10_power_lower"]).apply(format_power)
plot_df["high_90"] = (10 ** plot_df["log10_power_upper"]).apply(format_power)


# Plain-language reasons for the canon fights a single per-saga number cannot order (all pre-Frieza)
_MISS_REASONS: dict[tuple[int, str, str], str] = {
    (1, "Yamcha", "Goku"): "Rematch: Yamcha got the upper hand while Goku was starving; Goku beat him once fed.",
    (5, "Tien", "Goku"): "Ring-out: Tien won the 22nd tournament on a technicality, not raw power.",
    (6, "King Piccolo", "Goku"): "Rematch: King Piccolo won the first fight, Goku the second. One number per saga can't rank both.",
    (6, "Goku", "King Piccolo"): "Rematch: King Piccolo won the first fight, Goku the second. One number per saga can't rank both.",
    (8, "Gohan", "Raditz"): "Rage burst: Gohan's hidden power spiked for a single headbutt.",
    (9, "Gohan", "Vegeta"): "Rage burst: Great Ape Gohan landed on a battered Vegeta.",
    (10, "Zarbon", "Vegeta"): "Transformation: Zarbon won in his monster form, which has no official reading.",
    (11, "Recoome", "Vegeta"): "Timing: Recoome won before Vegeta's Zenkai; the official 250,000 comes after it.",
    (12, "Piccolo", "Frieza"): "Form by form: Piccolo beat Frieza's second form, then lost to the next.",
    (12, "Frieza", "Piccolo"): "Form by form: Piccolo beat Frieza's second form, then lost to the next.",
    (12, "Vegeta", "Frieza"): "Boast, not a result: Vegeta claimed he was stronger than Frieza's first form.",
}


def _battle_record_html(preds: pd.DataFrame, battles: pd.DataFrame) -> str:
    """Fight record in plain words: how many canon wins the ladder puts the right way round, plus every miss."""
    df = preds.reset_index(drop=True)
    pairs, offs, _ = _extract_battle_constraints(df, battles, ["decisive_win", "stated_superior"])
    pr = df["log10_power_pred"].to_numpy()
    if len(pairs) == 0:
        return ""
    ok = (pr[pairs[:, 0]] + offs[:, 0]) > (pr[pairs[:, 1]] + offs[:, 1])
    post = df["saga_index"].to_numpy()[pairs[:, 0]] >= 13
    misses = []
    for (w, l), hit in zip(pairs, ok):
        if hit:
            continue
        rw, rl = df.iloc[w], df.iloc[l]
        key = (int(rw["saga_index"]), str(rw["character_name"]), str(rl["character_name"]))
        misses.append((str(rw["saga"]), key[1], key[2], _MISS_REASONS.get(key, "Situational result in the source material.")))
    rows = "".join(
        f"<tr><td>{html.escape(saga_label(sg))}</td><td><b>{html.escape(w)}</b> beat {html.escape(l)}</td><td>{html.escape(r)}</td></tr>"
        for sg, w, l, r in misses
    )
    n_all, n_ok = len(ok), int(ok.sum())
    n_post, n_post_ok = int(post.sum()), int(ok[post].sum())
    return f"""
<div class="record-hero">
  <div class="record-tile"><div class="big">{n_ok} <span>of {n_all}</span></div>
    <div class="lbl">canon fights where the winner is ranked stronger</div>
    <div class="sub">Every saga, Emperor Pilaf to Kid Buu</div></div>
  <div class="record-tile"><div class="big">{n_post_ok} <span>of {n_post}</span></div>
    <div class="lbl">fights after Frieza, where no official numbers exist</div>
    <div class="sub">The sagas this model had to estimate</div></div>
  <div class="record-tile"><div class="big">{n_all - n_ok}</div>
    <div class="lbl">explained exceptions</div>
    <div class="sub">Rematches, rage bursts, ring-outs and mid-fight transformations</div></div>
</div>
<details class="record-misses"><summary>Why the {n_all - n_ok} exceptions can't be "fixed"</summary>
<p>The scale gives each fighter one number per saga. A rematch the other way round, or a win that came from a
one-off burst rather than raw power, can't fit any single number without breaking the official readings.</p>
<table><thead><tr><th>Arc › Saga</th><th>Result</th><th>Why the ladder disagrees</th></tr></thead><tbody>{rows}</tbody></table>
</details>
"""

tab1, tab2, tab3 = st.tabs([
    "Power Progression",
    "Battle Record",
    "Matchup Explorer",
])

with tab1:
    if plot_df.empty:
        st.warning("Select at least one fighter in the sidebar.")
    else:
        st.subheader("Power Progression")
        st.caption(
            ("How each selected fighter's power changes arc by arc (their peak within each arc). "
             if by_arc else "How each selected fighter's power changes saga by saga. ")
            + "Hover a point for the saga, form, base power and estimate range. Unfold an arc below to see its sagas."
        )
        prog_controls = st.container(border=True)
        form_mode = prog_controls.radio(
            "Form Mode",
            options=["Peak Form", "Base Form (1x)"],
            horizontal=True,
        )
        unfolded_arcs: list[str] = []
        if by_arc:
            unfolded_arcs = prog_controls.pills(
                "Unfold arcs into sagas",
                options=arc_names,
                selection_mode="multi",
                default=[],
                key="unfold_arcs",
                help="Click an arc to show each of its sagas on the chart; click again to fold it back.",
            ) or []

        chart_df = plot_df[plot_df["saga"].isin(visible_sagas)].copy().sort_values("saga_index")
        if form_mode.startswith("Base"):
            chart_df["metric_log10"] = chart_df["display_base_log10"]
            chart_df["metric_raw"] = 10 ** chart_df["display_base_log10"]
            chart_df["metric_label"] = chart_df["base_fmt"]
            chart_df["shown_form"] = "Base (1x)"
            metric_title = "Base Power"
        else:
            chart_df["metric_log10"] = chart_df["true_peak_log10"]
            chart_df["metric_raw"] = 10 ** chart_df["true_peak_log10"]
            chart_df["metric_label"] = chart_df["peak_fmt"]
            chart_df["shown_form"] = chart_df["true_peak_form"]
            metric_title = "Peak Form Power"

        if by_arc:
            # Folded arcs show each fighter's peak in the arc; unfolded arcs show every saga
            short_label = chart_df["saga"].str.replace(" Saga", "", regex=False)
            arc_of = chart_df["saga"].map(SAGA_TO_ARC)
            chart_df["x_label"] = np.where(arc_of.isin(unfolded_arcs), short_label, arc_of)
            chart_df = chart_df.sort_values("metric_log10").groupby(["character_name", "x_label"], as_index=False).tail(1)
            chart_df = chart_df.sort_values("saga_index")
            short_visible = []
            for arc in arc_names:
                if arc in unfolded_arcs:
                    short_visible += [sg.replace(" Saga", "") for sg in ARC_SAGAS[arc]]
                else:
                    short_visible.append(arc)
        else:
            chart_df["x_label"] = chart_df["saga"].str.replace(" Saga", "", regex=False)
            short_visible = [s.replace(" Saga", "") for s in visible_sagas]

        y_field = "metric_log10" if selected_scale == "Log10 Power" else "metric_raw"
        fig = go.Figure()
        ann_items: list[dict[str, object]] = []
        for fighter in selected_fighters:
            f_df = chart_df[chart_df["character_name"] == fighter].sort_values("saga_index")
            if f_df.empty:
                continue
            color = FIGHTER_COLORS.get(fighter)
            short_sagas = f_df["x_label"].tolist()
            fig.add_trace(
                go.Scatter(
                    x=short_sagas,
                    y=f_df[y_field],
                    mode="lines+markers",
                    name=fighter,
                    marker={"size": 8, "line": {"width": 1.5, "color": "#ffffff"}, **({"color": color} if color else {})},
                    line={"width": 3, **({"color": color} if color else {})},
                    customdata=f_df[["saga", "shown_form", "peak_fmt", "base_fmt", "data_source", "low_90", "high_90"]].to_numpy(),
                    hovertemplate=(
                        "<b>%{fullData.name}</b><br>"
                        "Saga: %{customdata[0]}<br>"
                        "Form: %{customdata[1]}<br>"
                        "Peak Form Power: %{customdata[2]}<br>"
                        "Base (1x): %{customdata[3]}<br>"
                        "Source: %{customdata[4]}<br>"
                        "90% Laplace CI: %{customdata[5]} – %{customdata[6]}<extra></extra>"
                    ),
                )
            )
            last_row = f_df.iloc[-1]
            last_x = short_sagas[-1]
            x_idx = short_visible.index(last_x) if last_x in short_visible else len(short_visible) - 1
            ann_items.append({
                "fighter": fighter,
                "x": last_x,
                "x_idx": x_idx,
                "y_log": float(last_row["metric_log10"]),
                "text": f"<span style='color:{color or '#e2e8f0'}'>●</span> {fighter} ({last_row['metric_label']})",
                "color": color or "#e2e8f0",
            })

        # De-overlap end-of-line annotations in pixel space so labels never collide cleanly across Log/Linear scales
        if ann_items:
            y_vals = chart_df["metric_log10"].to_numpy()
            y_span = max(float(y_vals.max() - y_vals.min()), 1.0)
            px_per_unit = 330.0 / y_span
            ann_items.sort(key=lambda d: (float(d["y_log"]), int(d["x_idx"])))
            placed_px: list[tuple[int, float]] = []
            for item in ann_items:
                raw_px = float(item["y_log"]) * px_per_unit
                adj_px = raw_px
                x_i = int(item["x_idx"])
                for x_j, px_j in placed_px:
                    if abs(x_i - x_j) <= 3 and adj_px - px_j < 21.0:
                        adj_px = px_j + 21.0
                placed_px.append((x_i, adj_px))
                fig.add_annotation(
                    x=item["x"],
                    y=float(item["y_log"]),
                    yshift=float(adj_px - raw_px),
                    xshift=8,
                    text=str(item["text"]),
                    showarrow=False,
                    xanchor="left",
                    yanchor="middle",
                    bgcolor="rgba(11, 17, 32, 0.86)",
                    borderpad=2,
                    font={"size": 12, "color": "#e2e8f0"},
                )

        last_official = "Frieza"
        if last_official in short_visible and short_visible.index(last_official) < len(short_visible) - 1:
            frieza_pos = short_visible.index(last_official)
            fig.add_vline(
                x=frieza_pos + 0.5,
                line_dash="dash",
                line_color="rgba(160, 160, 160, 0.7)",
                annotation_text="Official readings | Estimated →",
                annotation_position="top left",
            )

        fig.update_xaxes(title_text=("Arc" if not unfolded_arcs else "Arc / saga") if by_arc else "Saga", categoryorder="array", categoryarray=short_visible, tickangle=0 if len(short_visible) <= 6 else -28)
        fig.update_yaxes(
            title_text=f"{metric_title} ({'Log10' if selected_scale == 'Log10 Power' else 'Power Level'})",
            type="linear" if selected_scale == "Log10 Power" else "log",
        )
        fig.update_layout(
            title=f"{metric_title} by Saga (up to 5 fighters)",
            template="plotly_dark",
            paper_bgcolor="#0b1120",
            plot_bgcolor="#0f172a",
            font={"color": "#f8fafc"},
            legend={"orientation": "h", "yanchor": "top", "y": -0.26, "xanchor": "left", "x": 0},
            height=500,
            margin={"t": 56, "r": 150, "b": 110},
            hovermode="closest",
        )
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Scouter Power Ladder")
        st.caption("Five fighters per page. Rank a saga by peak power, break out every form and attack, or follow one fighter's career.")
        ladder_controls = st.container(border=True)
        c_scope, c_comp, c_mode = ladder_controls.columns([1.8, 2.2, 1.5])
        with c_scope:
            ladder_scope = st.selectbox(
                "Ladder Focus",
                options=[
                    "All Combatants",
                    "Z-Fighters Only",
                    "Selected Fighters",
                    "One Fighter's Career",
                ],
                index=0,
            )
        with c_comp:
            ladder_layout = st.radio(
                "Ladder View / Comparison",
                options=[
                    "Peak Power Ladder",
                    "Forms & Attacks (Ranked)",
                    "Chronological Story Progression",
                    "Compare: Peak vs. Chronological",
                ],
                index=0,
                horizontal=True,
            )
        with c_mode:
            pillar_scale = st.radio(
                "Pillar Height Scale",
                options=["Linear (True Scale)", "Log10 (All Tiers)"],
                index=0,
                horizontal=True,
            )

        c_sub, c_who_pick, c_chk = ladder_controls.columns([2.0, 2.4, 1.6])
        pick_slot = c_who_pick.empty()
        if ladder_scope == "One Fighter's Career":
            pick_slot.empty()
            with c_sub:
                career_fighter = st.selectbox(
                    "Track Character Career",
                    options=all_fighters,
                    index=all_fighters.index("Gohan") if "Gohan" in all_fighters else 0,
                )
            ladder_saga = f"{career_fighter} (Full Career)"
            ladder_sagas = visible_sagas
            picked_fighters = [career_fighter]
        else:
            with c_sub:
                if by_arc:
                    ladder_arc = st.selectbox(
                        "Arc",
                        options=arc_names,
                        index=arc_names.index("Androids") if "Androids" in arc_names else 0,
                        format_func=arc_label,
                    )
                    saga_pick = st.selectbox(
                        "Saga",
                        options=[WHOLE_ARC] + ARC_SAGAS[ladder_arc],
                        index=0,
                        format_func=lambda x: x if x == WHOLE_ARC else x.replace(" Saga", ""),
                        help="Whole arc ranks each fighter by their peak anywhere in the arc; pick a saga to unfold it.",
                    )
                    ladder_sagas = ARC_SAGAS[ladder_arc] if saga_pick == WHOLE_ARC else [saga_pick]
                    ladder_saga = arc_label(ladder_arc) if saga_pick == WHOLE_ARC else saga_pick
                else:
                    ladder_saga = st.selectbox(
                        "Saga",
                        options=visible_sagas,
                        index=visible_sagas.index("Cell Games Saga") if "Cell Games Saga" in visible_sagas else 0,
                        format_func=saga_label,
                    )
                    ladder_sagas = [ladder_saga]
            subarc_fighters = sorted(preds_df.loc[preds_df["saga"].isin(ladder_sagas), "character_name"].unique())
            if ladder_scope == "Selected Fighters":
                default_pick = [f for f in ("Gohan", "Perfect Cell", "Goku") if f in subarc_fighters][:2] or subarc_fighters[:2]
                picked_fighters = pick_slot.multiselect(
                    "Pick Fighters",
                    options=subarc_fighters,
                    default=default_pick,
                )
            else:
                pick_slot.empty()
                picked_fighters = []

        with c_chk:
            include_attacks = st.checkbox(
                "Include Signature Attacks & Battle States",
                value=True,
                help="Show story-defining attacks (Father-Son Kamehameha, Special Beam Cannon, Spirit Bomb, Neo Tri-Beam, Final Flash) & injured states.",
            )
            ranked_manga_only = st.checkbox(
                "Ranked Manga Combatants Only",
                value=True,
                help="Hide fighters who don't fight on-page in that saga (their value is carried from another saga).",
            )
            hide_outlier = st.checkbox(
                "Focus Below #1",
                value=False,
                help="Temporarily hide the #1 outlier so mid tiers rise clearly in Linear mode.",
            )

        def _build_peak_df() -> pd.DataFrame:
            if ladder_scope == "One Fighter's Career":
                d = preds_df[(preds_df["character_name"] == career_fighter) & preds_df["saga"].isin(visible_sagas)].copy()
            else:
                d = preds_df[preds_df["saga"].isin(ladder_sagas)].copy()
                if ranked_manga_only and "is_manga_observed" in d.columns:
                    d = d[d["is_manga_observed"] == True].copy()
                if ladder_scope == "Z-Fighters Only":
                    d = d[d["character_name"].isin(Z_FIGHTERS)].copy()
                elif ladder_scope == "Selected Fighters" and picked_fighters:
                    d = d[d["character_name"].isin(picked_fighters)].copy()
            if form_mode.startswith("Base"):
                d["val_raw"] = 10 ** d["display_base_log10"]
                d["form_shown"] = "Base (1x)"
            else:
                d["val_raw"] = [
                    float(10 ** peak_form_lookup.loc[(c, int(si)), "log10_power"])
                    if (c, int(si)) in peak_form_lookup.index
                    else float(10 ** lp)
                    for c, si, lp in zip(d["character_name"], d["saga_index"], d["display_log10"])
                ]
                d["form_shown"] = [
                    str(peak_form_lookup.loc[(c, int(si)), "form_name"])
                    if (c, int(si)) in peak_form_lookup.index
                    else str(fl)
                    for c, si, fl in zip(d["character_name"], d["saga_index"], d["peak_form_label"])
                ]
            d["entry_type"] = "Form"
            d["stage_order"] = 1
            if ladder_scope == "One Fighter's Career":
                if by_arc:  # one pillar per arc: the fighter's peak in that arc
                    d["arc_key"] = d["saga"].map(SAGA_TO_ARC)
                    d = d.sort_values("val_raw").groupby("arc_key", as_index=False).tail(1)
                    d["sub_caption"] = d["arc_key"].map(arc_label) + " · " + d["saga"].str.replace(" Saga", "", regex=False)
                else:
                    d["sub_caption"] = d["saga"].str.replace(" Saga", "", regex=False)
            elif len(ladder_sagas) > 1:
                d = peak_per_fighter(d)
                d["sub_caption"] = "Peak: " + d["saga"].str.replace(" Saga", "", regex=False)
            return d

        def _build_forms_df() -> pd.DataFrame:
            base_lookup = preds_df.set_index(["character_name", "saga_index"])["display_base_log10"].to_dict()
            if ladder_scope == "One Fighter's Career":
                d = forms_df[(forms_df["character_name"] == career_fighter) & forms_df["saga"].isin(visible_sagas)].copy()
            else:
                d = forms_df[forms_df["saga"].isin(ladder_sagas)].copy()
                if ranked_manga_only and "is_manga_observed" in d.columns:
                    d = d[d["is_manga_observed"] == True].copy()
                if ladder_scope == "Z-Fighters Only":
                    d = d[d["character_name"].isin(Z_FIGHTERS)].copy()
                elif ladder_scope == "Selected Fighters" and picked_fighters:
                    d = d[d["character_name"].isin(picked_fighters)].copy()
            if not include_attacks and "entry_type" in d.columns:
                d = d[~d["entry_type"].isin(["Signature Attack", "Battle State"])].copy()
            d["val_raw"] = d["power_level"].astype(float)
            d["form_shown"] = d["form_name"]
            d["display_base_log10"] = [
                base_lookup.get((c, int(si)), float(lp))
                for c, si, lp in zip(d["character_name"], d["saga_index"], d["log10_power"])
            ]
            if ladder_scope == "One Fighter's Career":
                d["sub_caption"] = d["saga"].str.replace(" Saga", "", regex=False)
            elif "entry_type" in d.columns:
                d["sub_caption"] = d["entry_type"].replace({"Signature Attack": "⚡ Attack"})
                if len(ladder_sagas) > 1:
                    d["sub_caption"] = d["saga"].str.replace(" Saga", "", regex=False) + " · " + d["sub_caption"]
            return d

        use_log = pillar_scale.startswith("Log10")
        compare_slot = st.empty()
        single_slot = st.empty()
        if ladder_layout == "Compare: Peak vs. Chronological":
            single_slot.empty()
            with compare_slot.container():
                col_left, col_right = st.columns(2)
                with col_left:
                    _render_paginated_ladder(
                        df=_build_peak_df(),
                        title_text=ladder_saga,
                        metric_title="Peak Power Ladder",
                        use_log_scale=use_log,
                        hide_top_outlier=hide_outlier,
                        sort_mode="ranked",
                        state_key="cmp_peak",
                        compact_width=True,
                    )
                with col_right:
                    _render_paginated_ladder(
                        df=_build_forms_df(),
                        title_text=ladder_saga,
                        metric_title="Chronological Forms & Attacks",
                        use_log_scale=use_log,
                        hide_top_outlier=hide_outlier,
                        sort_mode="chronological",
                        state_key="cmp_chrono",
                        compact_width=True,
                    )
        else:
            compare_slot.empty()
            with single_slot.container():
                if ladder_layout == "Peak Power Ladder":
                    _render_paginated_ladder(
                        df=_build_peak_df(),
                        title_text=ladder_saga,
                        metric_title=metric_title,
                        use_log_scale=use_log,
                        hide_top_outlier=hide_outlier,
                        sort_mode="ranked",
                        state_key="single_peak",
                    )
                elif ladder_layout == "Forms & Attacks (Ranked)":
                    _render_paginated_ladder(
                        df=_build_forms_df(),
                        title_text=ladder_saga,
                        metric_title="Forms, Absorptions & Attacks (Ranked)",
                        use_log_scale=use_log,
                        hide_top_outlier=hide_outlier,
                        sort_mode="ranked",
                        state_key="single_forms_ranked",
                    )
                else:
                    _render_paginated_ladder(
                        df=_build_forms_df(),
                        title_text=ladder_saga,
                        metric_title="Chronological Progression",
                        use_log_scale=use_log,
                        hide_top_outlier=hide_outlier,
                        sort_mode="chronological",
                        state_key="single_chrono",
                    )

        st.subheader("Comprehensive Form-Level Breakdown")
        st.caption("Every form and signature attack for the fighters selected in the sidebar, with its multiplier and estimate range.")
        form_filter = st.radio(
            "Table Rows",
            options=["All Active Forms", "Peak Form Only"],
            horizontal=True,
        )
        tbl = forms_df[
            forms_df["character_name"].isin(selected_fighters)
            & forms_df["saga"].isin(visible_sagas)
        ].copy()
        if form_filter == "Peak Form Only":
            tbl = tbl[tbl["is_peak_form"]]
        tbl["Power Level"] = tbl["power_level"].apply(format_power)
        tbl["90% Low"] = (10 ** tbl["log10_lower"]).apply(format_power)
        tbl["90% High"] = (10 ** tbl["log10_upper"]).apply(format_power)
        st.dataframe(
            tbl[["character_name", "saga", "form_name", "multiplier_label", "Power Level", "is_peak_form", "data_source", "90% Low", "90% High"]].rename(
                columns={
                    "character_name": "Fighter",
                    "saga": "Saga",
                    "form_name": "Form",
                    "multiplier_label": "Multiplier",
                    "is_peak_form": "Peak?",
                    "data_source": "Source",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

with tab2:
    st.markdown(_battle_record_html(preds_df, battles_df), unsafe_allow_html=True)

    st.subheader("Strongest in Each Arc" if by_arc else "Strongest in Each Saga")
    if by_arc:
        sc1, sc2 = st.columns(2)
        inspect_arc = sc1.selectbox("Arc", options=arc_names, index=arc_names.index("Androids") if "Androids" in arc_names else 0,
                                    format_func=arc_label, key="strongest_arc")
        inspect_pick = sc2.selectbox("Saga", options=[WHOLE_ARC] + ARC_SAGAS[inspect_arc], index=0, key="strongest_saga",
                                     format_func=lambda x: x if x == WHOLE_ARC else x.replace(" Saga", ""))
        inspect_sagas = ARC_SAGAS[inspect_arc] if inspect_pick == WHOLE_ARC else [inspect_pick]
        inspect_saga = arc_label(inspect_arc) if inspect_pick == WHOLE_ARC else inspect_pick
    else:
        inspect_saga = st.selectbox(
            "Saga",
            options=visible_sagas,
            index=visible_sagas.index("Imperfect Cell Saga") if "Imperfect Cell Saga" in visible_sagas else 0,
            format_func=saga_label,
        )
        inspect_sagas = [inspect_saga]
    saga_df = preds_df[preds_df["saga"].isin(inspect_sagas)].copy()
    saga_df["power_raw"] = [
        float(10 ** peak_form_lookup.loc[(c, int(si)), "log10_power"])
        if (c, int(si)) in peak_form_lookup.index
        else float(10 ** lp)
        for c, si, lp in zip(saga_df["character_name"], saga_df["saga_index"], saga_df["display_log10"])
    ]
    saga_df["shown_form_name"] = [
        str(peak_form_lookup.loc[(c, int(si)), "form_name"])
        if (c, int(si)) in peak_form_lookup.index
        else str(fl)
        for c, si, fl in zip(saga_df["character_name"], saga_df["saga_index"], saga_df["peak_form_label"])
    ]
    saga_df = peak_per_fighter(saga_df, "power_raw")
    if len(inspect_sagas) > 1:
        saga_df["shown_form_name"] = saga_df["shown_form_name"] + " (" + saga_df["saga"].str.replace(" Saga", "", regex=False) + ")"
    saga_df["power_label"] = [format_power(p) for p in saga_df["power_raw"]]
    top_saga_df = saga_df.sort_values("power_raw", ascending=False).head(12)

    fig_bar = px.bar(
        top_saga_df,
        x="character_name",
        y="power_raw",
        color="character_name",
        color_discrete_map=FIGHTER_COLORS,
        text="power_label",
        custom_data=["shown_form_name", "power_label"],
        log_y=True,
        title=f"Top Fighters in {inspect_saga}",
        labels={"character_name": "Fighter", "power_raw": "Peak Power Level"},
    )
    fig_bar.update_traces(
        textposition="outside",
        textfont={"size": 11},
        showlegend=False,
        cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>Peak Form: %{customdata[0]}<br>Power Level: %{customdata[1]}<extra></extra>",
    )
    fig_bar.update_xaxes(tickangle=-25)
    fig_bar.update_layout(
        template="plotly_dark",
        height=490,
        margin={"t": 70, "b": 70},
        paper_bgcolor="#0b1120",
        plot_bgcolor="#0f172a",
        font={"color": "#f8fafc"},
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    clean_battles = battles_df[
        battles_df["outcome_type"].isin(["decisive_win", "stated_superior", "draw"])
        & (battles_df["is_1v1_fair"] == True)
    ].copy()
    lookup = preds_df[["character_name", "saga_index", "display_log10", "log10_form_multiplier"]]
    battle_eval = (
        clean_battles.merge(
            lookup.rename(
                columns={
                    "character_name": "winner",
                    "display_log10": "winner_peak_log10",
                    "log10_form_multiplier": "winner_peak_mult",
                }
            ),
            on=["winner", "saga_index"],
            how="inner",
        )
        .merge(
            lookup.rename(
                columns={
                    "character_name": "loser",
                    "display_log10": "loser_peak_log10",
                    "log10_form_multiplier": "loser_peak_mult",
                }
            ),
            on=["loser", "saga_index"],
            how="inner",
        )
        .sort_values("saga_index")
    )
    battle_eval["winner_log10"] = [
        p - pm + _form_log10_multiplier(f, pm)
        for p, pm, f in zip(battle_eval["winner_peak_log10"], battle_eval["winner_peak_mult"], battle_eval["winner_form"])
    ]
    battle_eval["loser_log10"] = [
        p - pm + _form_log10_multiplier(f, pm)
        for p, pm, f in zip(battle_eval["loser_peak_log10"], battle_eval["loser_peak_mult"], battle_eval["loser_form"])
    ]
    battle_eval["Winner Power"] = (10 ** battle_eval["winner_log10"]).apply(format_power)
    battle_eval["Loser Power"] = (10 ** battle_eval["loser_log10"]).apply(format_power)
    battle_eval["Model Hit"] = [
        True if ot == "draw" and abs(wl - ll) < 0.35 else (wl > ll)
        for ot, wl, ll in zip(battle_eval["outcome_type"], battle_eval["winner_log10"], battle_eval["loser_log10"])
    ]
    st.subheader("Every Canon Fight, Checked")
    st.caption(f"{len(battle_eval)} fair one-on-one fights, draws and on-page statements. \"Ladder Agrees\" shows whether the winner is ranked stronger.")
    st.dataframe(
        battle_eval[["saga", "outcome_type", "winner", "winner_form", "Winner Power", "loser", "loser_form", "Loser Power", "Model Hit"]].rename(
            columns={"saga": "Saga", "outcome_type": "Type", "winner": "Winner", "winner_form": "Winner Form", "loser": "Loser", "loser_form": "Loser Form", "Model Hit": "Ladder Agrees"}
        ),
        use_container_width=True,
        hide_index=True,
    )

with tab3:
    st.subheader("Compare Any Two Fighters")
    st.caption("Pick any fighter, saga and form on each side.")
    form_fighters = sorted(forms_df["character_name"].unique())
    col1, col2 = st.columns(2)

    with col1:
        fighter_a = st.selectbox(
            "Fighter A",
            options=form_fighters,
            index=form_fighters.index("Gohan") if "Gohan" in form_fighters else 0,
        )
        sagas_a = [s for s in visible_sagas if s in set(forms_df.loc[forms_df["character_name"] == fighter_a, "saga"])] \
            or [s for s in SUBARC_ORDER if s in set(forms_df.loc[forms_df["character_name"] == fighter_a, "saga"])]
        saga_a = st.selectbox(
            "Saga A",
            format_func=saga_label,
            options=sagas_a,
            index=sagas_a.index("Fusion Saga") if "Fusion Saga" in sagas_a else len(sagas_a) - 1,
        )
        forms_a = forms_df.loc[(forms_df["character_name"] == fighter_a) & (forms_df["saga"] == saga_a), "form_name"].tolist()
        form_a = st.selectbox(
            "Form A",
            options=forms_a,
            index=forms_a.index("Ultimate") if "Ultimate" in forms_a else len(forms_a) - 1,
        )

    with col2:
        fighter_b = st.selectbox(
            "Fighter B",
            options=form_fighters,
            index=form_fighters.index("Goku") if "Goku" in form_fighters else 0,
        )
        sagas_b = [s for s in visible_sagas if s in set(forms_df.loc[forms_df["character_name"] == fighter_b, "saga"])] \
            or [s for s in SUBARC_ORDER if s in set(forms_df.loc[forms_df["character_name"] == fighter_b, "saga"])]
        saga_b = st.selectbox("Saga B", options=sagas_b, index=len(sagas_b) - 1, format_func=saga_label)
        forms_b = forms_df.loc[(forms_df["character_name"] == fighter_b) & (forms_df["saga"] == saga_b), "form_name"].tolist()
        form_b = st.selectbox("Form B", options=forms_b, index=0)

    row_a = forms_df[(forms_df["character_name"] == fighter_a) & (forms_df["saga"] == saga_a) & (forms_df["form_name"] == form_a)].iloc[0]
    row_b = forms_df[(forms_df["character_name"] == fighter_b) & (forms_df["saga"] == saga_b) & (forms_df["form_name"] == form_b)].iloc[0]

    pow_a = float(row_a["power_level"])
    pow_b = float(row_b["power_level"])
    label_a = f"{fighter_a} ({saga_a} — {form_a})"
    label_b = f"{fighter_b} ({saga_b} — {form_b})"

    if pow_a >= pow_b:
        ratio = pow_a / max(pow_b, 1e-9)
        st.success(f"**{label_a}** leads with **{format_power(pow_a)}** vs. **{format_power(pow_b)}** ({ratio:,.1f}x stronger)")
    else:
        ratio = pow_b / max(pow_a, 1e-9)
        st.success(f"**{label_b}** leads with **{format_power(pow_b)}** vs. **{format_power(pow_a)}** ({ratio:,.1f}x stronger)")

    matchup_df = pd.DataFrame(
        [
            {"Contender": label_a, "Power": pow_a, "Label": format_power(pow_a), "Source": row_a["data_source"]},
            {"Contender": label_b, "Power": pow_b, "Label": format_power(pow_b), "Source": row_b["data_source"]},
        ]
    )
    fig_matchup = px.bar(
        matchup_df,
        x="Contender",
        y="Power",
        color="Source",
        text="Label",
        log_y=True,
        title="Matchup Comparison",
    )
    fig_matchup.update_traces(textposition="outside")
    fig_matchup.update_layout(template="plotly_dark", paper_bgcolor="#0b1120", plot_bgcolor="#0f172a", font={"color": "#f8fafc"})
    st.plotly_chart(fig_matchup, use_container_width=True)
