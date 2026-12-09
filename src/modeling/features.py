"""Milestone 4a: Load dbt gold marts from DuckDB and engineer ML features.

Pipeline role:
    Reads clean, tested analytics tables from ``data/dbz.duckdb`` (built by dbt),
    applies ``log10`` target scaling to tame multi-order-of-magnitude power jumps,
    and constructs domain features for extrapolative modeling.
"""

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DUCKDB_PATH = PROJECT_ROOT / "data" / "dbz.duckdb"

# Canonical saga progression order for temporal/arc-index splitting (23 chronological canon subarcs)
PRE_ANDROID_SAGAS = [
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
]
POST_FRIEZA_SAGAS = [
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


def load_mart_table(table_name: str = "mart_fighter_saga_features") -> pd.DataFrame:
    """Query a dbt mart table from the local DuckDB warehouse."""
    if not table_name.isidentifier():
        raise ValueError(f"Invalid table name: {table_name}")
    with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
        return con.execute(f"SELECT * FROM main.{table_name}").df()


# Canonical elapsed time (years) between consecutive subarcs (1..23); 18->19 is 0.0 (tournament day, zero training)
INTER_SAGA_YEARS: dict[int, float] = {
    1: 0.0, 2: 0.67, 3: 0.08, 4: 0.02, 5: 3.00, 6: 0.01, 7: 3.00,
    8: 5.00, 9: 1.00, 10: 0.12, 11: 0.02, 12: 0.01, 13: 1.50, 14: 3.00,
    15: 0.02, 16: 0.02, 17: 0.03, 18: 7.00, 19: 0.0, 20: 0.003,
    21: 0.003, 22: 0.005, 23: 0.003,
}

# Round 4 policy: map unobserved (non-fighting in manga) fighters by exact saga name -> carry forward with zero edges
UNOBSERVED_MANGA_BY_SAGA: dict[str, set[str]] = {
    "Imperfect Cell Saga": {"Goku", "Gohan", "Vegeta", "Future Trunks", "Android 18", "Krillin"},
    "Perfect Cell Saga": {"Goku", "Gohan", "Piccolo", "Android 16", "Android 18", "Krillin", "Tien"},
    "Cell Games Saga": {"Krillin", "Tien", "Yamcha", "Android 17", "Android 18"},
    "Great Saiyaman Saga": {"Goku", "Piccolo", "Android 18", "Krillin", "Tien"},
    "World Tournament Saga": {"Goku", "Vegeta", "Piccolo", "Android 18", "Krillin", "Tien"},
    "Babidi Saga": {"Piccolo", "Android 18", "Krillin", "Tien"},
    "Majin Buu Saga": {"Krillin", "Tien", "Android 18"},
    "Fusion Saga": {"Goku", "Vegeta", "Krillin", "Tien"},
    "Kid Buu Saga": {"Gohan", "Piccolo", "Goten", "Trunks", "Krillin", "Tien"},
}


def engineer_power_features(df: pd.DataFrame) -> pd.DataFrame:
    """Transform raw mart columns into log-scale target and domain features."""
    df = df.copy()
    df = df[df["character_name"] != "Gogeta"].copy()
    # Map 23 chronological subarcs onto continuous time-aware progression (18->19 is explicitly 1 month)
    arc_stage_map = {
        1: 0.90, 2: 1.15, 3: 1.25, 4: 1.32, 5: 1.75, 6: 1.82, 7: 2.15,
        8: 2.55, 9: 2.78, 10: 2.95, 11: 3.08, 12: 3.20,
        13: 3.55, 14: 4.00, 15: 4.20, 16: 4.45, 17: 4.70,
        18: 5.30, 19: 5.33, 20: 5.36, 21: 5.40, 22: 5.55, 23: 5.65,
    }
    df["arc_stage"] = df["saga_index"].map(arc_stage_map).fillna(df["saga_index"].astype(float))
    df["delta_t_years"] = df["saga_index"].map(INTER_SAGA_YEARS).fillna(0.1)
    df["base_log10_power"] = df["base_log10_power_level"]
    df["log10_power"] = df["peak_log10_power_level"]
    df["log_saga"] = np.log(df["arc_stage"])
    df["has_prior_power"] = df["last_known_base_log10_power"].notna().astype(int)

    # Impute unobserved newcomer base priors from Sagas 1-12 lower-quartile baseline (keeps minor humans grounded)
    train_known = df[(df["split_partition"] == "train") & (df["base_log10_power"].notna())]
    default_base = float(train_known["base_log10_power"].quantile(0.25))
    df["last_base_log10_filled"] = df["last_known_base_log10_power"].fillna(default_base)
    df["is_saiyan_int"] = df["is_saiyan_lineage"].astype(int)
    df["saiyan_x_log_saga"] = df["is_saiyan_int"] * df["log_saga"]
    if "reading_weight" in df.columns:
        df["reading_weight"] = df["reading_weight"].fillna(1.0).astype(float)
    else:
        df["reading_weight"] = 1.0
    if "has_estimate_only" in df.columns:
        df["has_estimate_only"] = df["has_estimate_only"].fillna(0).astype(int)
    else:
        df["has_estimate_only"] = 0
    df["is_manga_observed"] = [
        c not in UNOBSERVED_MANGA_BY_SAGA.get(s, set())
        for c, s in zip(df["character_name"], df["saga"])
    ]
    df["observation_status"] = [
        "Carry-Forward (Unobserved)" if not obs else ("Canonical" if pd.notna(lp) else "Extrapolated (Ranked)")
        for obs, lp in zip(df["is_manga_observed"], df["log10_power"])
    ]

    # Strictly official transformation multipliers (Manga / Daizenshuu 7 / Super Exciting Guide)
    # Arcs 1-12: Pre-Android DB through Frieza; 13 Trunks, 14 Androids, 15 Imperfect Cell,
    # 16 Perfect Cell, 17 Cell Games, 18 Great Saiyaman, 19 World Tournament, 20 Babidi,
    # 21 Majin Buu, 22 Fusion, 23 Kid Buu.
    form_multipliers = {
        ("Goku", 1): 10.0,            # Great Ape (10x)
        ("Goku", 9): 4.0,             # Kaioken x4 (4x)
        ("Vegeta", 9): 10.0,          # Great Ape (10x)
        ("Goku", 11): 2.0,            # Kaioken x2 (90,000 -> 180,000)
        ("Goku", 12): 50.0,           # Super Saiyan (50x)
        ("Frieza", 12): 120_000_000 / 530_000,  # Final Form 100% vs First Form
        ("Future Trunks", 13): 50.0,  # Super Saiyan (50x)
        ("Goku", 13): 50.0,           # Super Saiyan (50x) — Vegeta is still Base in Trunks Saga
        ("Goku", 14): 50.0,
        ("Vegeta", 14): 50.0,         # First unveils Super Saiyan vs Android 19
        ("Future Trunks", 14): 50.0,
        ("Goku", 15): 50.0,
        ("Vegeta", 15): 50.0,         # Carry-forward from Androids Saga (inside HTC during Imperfect Cell)
        ("Future Trunks", 15): 50.0,  # Carry-forward from Androids Saga (inside HTC during Imperfect Cell)
        ("Goku", 16): 50.0,           # Carry-forward (inside HTC all Perfect Cell Saga)
        ("Vegeta", 16): 90.0,         # Super Saiyan Grade 2 (~1.8x SSJ) vs Semi-Perfect & Perfect Cell
        ("Future Trunks", 16): 110.0, # Super Saiyan Grade 3 raw output (~2.2x SSJ) vs Perfect Cell
        ("Goku", 17): 50.0,           # Full Power Super Saiyan (50x)
        ("Vegeta", 17): 50.0,         # Post-2nd HTC SSJ (50x)
        ("Future Trunks", 17): 50.0,  # Post-2nd HTC SSJ (50x)
        ("Gohan", 17): 100.0,         # Super Saiyan 2 (100x)
        ("Goku", 18): 50.0,
        ("Vegeta", 18): 50.0,
        ("Gohan", 18): 50.0,          # Super Saiyan only: no SSJ2 shown in Great Saiyaman (first SSJ2 vs Kibito at the tournament)
        ("Goten", 18): 50.0,
        ("Trunks", 18): 50.0,
        ("Goku", 19): 50.0,
        ("Vegeta", 19): 50.0,
        ("Gohan", 19): 100.0,
        ("Goten", 19): 50.0,
        ("Trunks", 19): 50.0,
        ("Goku", 20): 100.0,          # Super Saiyan 2 (100x)
        ("Vegeta", 20): 100.0,        # Majin Super Saiyan 2 (100x)
        ("Gohan", 20): 100.0,         # Super Saiyan 2 (100x)
        ("Goku", 21): 400.0,          # Super Saiyan 3 (400x)
        ("Vegeta", 21): 100.0,
        ("Gohan", 21): 100.0,
        ("Goten", 21): 50.0,
        ("Trunks", 21): 50.0,
        ("Gotenks", 21): 1.0,         # Untrained Gotenks fought Innocent Buu in Base only
        ("Goku", 22): 400.0,
        ("Vegeta", 22): 100.0,
        ("Goten", 22): 50.0,
        ("Trunks", 22): 50.0,
        ("Gotenks", 22): 400.0,       # Super Saiyan 3 (400x)
        ("Vegito", 22): 50.0,         # Super Vegito (50x)
        ("Goku", 23): 400.0,
        ("Vegeta", 23): 100.0,
        ("Gotenks", 23): 400.0,
    }
    df["log10_form_multiplier"] = [
        np.log10(form_multipliers.get((c, s), 1.0))
        for c, s in zip(df["character_name"], df["saga_index"])
    ]
    df["peak_form_label"] = [
        _peak_form_label(c, s) for c, s in zip(df["character_name"], df["saga_index"])
    ]
    return df


def _peak_form_label(character: str, saga_index: int) -> str:
    """Return the canonical peak form or state name for (character, subarc)."""
    if character == "Goku":
        if saga_index == 1:
            return "Great Ape"
        if saga_index == 9:
            return "Kaioken x4"
        if saga_index == 11:
            return "Kaioken x2"
        if 12 <= saga_index <= 19:
            return "Super Saiyan"
        if saga_index == 20:
            return "Super Saiyan 2"
        if saga_index >= 21:
            return "Super Saiyan 3"
    if character == "Vegeta":
        if saga_index == 9:
            return "Great Ape"
        if saga_index == 16:
            return "Super Saiyan (Grade 2)"
        if saga_index in (14, 15, 17, 18, 19):
            return "Super Saiyan"
        if saga_index >= 20:
            return "Majin SSJ2" if saga_index in (20, 21, 22) else "Super Saiyan 2"
    if character == "Gohan":
        if saga_index == 18:
            return "Super Saiyan"
        if 17 <= saga_index <= 21:
            return "Super Saiyan 2"
        if saga_index >= 22:
            return "Ultimate"
    if character == "Future Trunks" and 13 <= saga_index <= 17:
        if saga_index == 16:
            return "Super Saiyan (Grade 3)"
        return "Super Saiyan"
    if character in ("Goten", "Trunks") and saga_index >= 18:
        return "Super Saiyan"
    if character == "Gotenks":
        if saga_index == 21:
            return "Base"
        return "Super Saiyan 3" if saga_index >= 22 else "Super Saiyan"
    if character == "Vegito":
        return "Super Vegito (SSJ)"
    if character == "Piccolo":
        if saga_index == 12:
            return "Fused with Nail"
        if 15 <= saga_index <= 16:
            return "Fused with Kami"
        if saga_index == 17:
            return "Post-Time Chamber"
        if saga_index >= 18:
            return "Super Namekian"
    if character == "Frieza" and saga_index == 12:
        return "Final Form (100%)"
    if character == "Frieza" and saga_index == 13:
        return "Mecha Frieza"
    if character == "Perfect Cell":
        return "Super Perfect (Post-Self-Destruct Zenkai)" if saga_index == 17 else "Perfect Form"
    if character == "Innocent Buu":
        return "Fat Buu (Base)" if saga_index <= 21 else "Good Buu (Base)"
    if character == "Imperfect Cell" and saga_index == 15:
        return "Millions Absorbed"
    # Super Buu's main row is his base value (~SSJ3 Gotenks); Buutenks/Buuhan live in the forms table
    return "Base / Signature Form"


def expand_form_power_levels(preds_df: pd.DataFrame) -> pd.DataFrame:
    """Expand each (character, subarc) into chronological forms, battle states, absorptions, and iconic attacks."""
    pred_lookup = {
        (r["character_name"], int(r["saga_index"])): float(
            r["log10_power"] if pd.notna(r["log10_power"]) else r["log10_power_pred"]
        )
        for _, r in preds_df.iterrows()
    }
    base_lookup = {
        (r["character_name"], int(r["saga_index"])): float(
            r["base_log10_power"] if pd.notna(r.get("base_log10_power")) else r["log10_base_pred"]
        )
        for _, r in preds_df.iterrows()
    }
    rows = []
    for _, r in preds_df.iterrows():
        c = r["character_name"]
        s = int(r["saga_index"])
        saga = r["saga"]
        source = str(r.get("observation_status") or ("Canonical" if pd.notna(r["log10_power"]) else "Extrapolated (Ranked)"))
        is_obs = bool(r.get("is_manga_observed", True))
        base_log10 = float(r["base_log10_power"] if pd.notna(r.get("base_log10_power")) else r["log10_base_pred"])
        peak_log10 = float(r["log10_power"] if pd.notna(r.get("log10_power")) else r["log10_power_pred"])
        half_ci = 0.0 if source == "Canonical" else float((r["log10_power_upper"] - r["log10_power_lower"]) / 2.0)

        mult_val = round(10.0 ** float(r["log10_form_multiplier"]), 4)
        # Tuple: (form_name, mult_num, log10_val, mult_label, entry_type, is_natural_peak)
        stages: list[tuple[str, float, float, str, str, bool]] = []

        if c == "Goku" and s == 8:
            stages.append(("Weighted Base", 0.80, np.log10(334.0), "Weighted", "Battle State", False))
            stages.append(("Base (Unweighted)", 1.0, peak_log10, "1x Base", "Base", True))
            stages.append(("Kamehameha", 2.22, np.log10(924.0), "2.2x Blast", "Signature Attack", False))
        elif c == "Piccolo" and s == 8:
            stages.append(("Weighted Base", 0.79, np.log10(322.0), "Weighted", "Battle State", False))
            stages.append(("Base (Unweighted)", 1.0, np.log10(408.0), "1x Base", "Base", True))
            stages.append(("Special Beam Cannon", 3.63, np.log10(1480.0), "3.6x Piercing", "Signature Attack", False))  # 2nd firing, ep. 5
        elif c == "Gohan" and s == 8:
            stages.append(("Calm (Base)", 1.0, np.log10(1.0), "Suppressed (1)", "Base", False))
            stages.append(("Enraged Headbutt", np.nan, peak_log10, "Rage Spike", "Signature Attack", True))
        elif c == "Goku" and s == 9:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Kaioken x3", 3.0, base_log10 + np.log10(3.0), "3x", "Form", False))
            stages.append(("Kaioken x4", 4.0, peak_log10, "4x", "Form", True))
            stages.append(("Kaioken x4 Kamehameha", 4.8, base_log10 + np.log10(4.8), "4.8x Beam", "Signature Attack", False))
        elif c == "Vegeta" and s == 9:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Galick Gun", 1.5, base_log10 + np.log10(1.5), "1.5x Blast", "Signature Attack", False))
            stages.append(("Great Ape", 10.0, peak_log10, "10x", "Form", True))
        elif c == "Tien" and s == 9:
            stages.append(("Base", 1.0, peak_log10, "1x", "Base", True))
            stages.append(("One-Arm Tri-Beam", 1.75, peak_log10 + np.log10(1.75), "1.8x Burst", "Signature Attack", False))
        elif c == "Vegeta" and s == 11:
            stages.append(("vs Recoome", 1.0, np.log10(30_000.0), "Pre-Zenkai", "Battle State", False))
            stages.append(("Post-Recoome Zenkai", 8.33, peak_log10, "Zenkai", "Base", True))
        elif c == "Frieza" and s == 12:
            stages.append(("First Form", 1.0, np.log10(530_000.0), "530K", "Base", False))
            stages.append(("Second Form", 2.0, np.log10(1_060_000.0), "~2x 1st", "Form", False))
            stages.append(("Third Form", 4.15, np.log10(2_200_000.0), "~4.2x 1st", "Form", False))
            stages.append(("Final Form (50%)", 113.2, np.log10(60_000_000.0), "50% Power", "Form", False))
            stages.append(("Final Form (100%)", mult_val, peak_log10, "100% Full", "Form", True))
        elif c == "Goku" and s == 12:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Kaioken x10", 10.0, base_log10 + 1.0, "10x", "Form", False))
            stages.append(("Kaioken x20", 20.0, base_log10 + np.log10(20.0), "20x", "Form", False))
            stages.append(("Large Spirit Bomb", 25.0, np.log10(75_000_000.0), "25x Spirit", "Signature Attack", False))
            stages.append(("Super Saiyan", 50.0, peak_log10, "50x", "Form", True))
        elif c == "Goku" and s == 14:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("SSJ (Heart Virus)", 32.0, peak_log10 - 0.19, "Sick (~64%)", "Battle State", False))
            stages.append(("Super Saiyan", 50.0, peak_log10, "50x", "Form", True))
        elif c == "Vegeta" and s == 14:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Super Saiyan", 50.0, peak_log10, "50x", "Form", True))
            stages.append(("Big Bang Attack", 67.5, peak_log10 + np.log10(1.35), "1.35x Blast", "Signature Attack", False))
        elif c == "Piccolo" and s == 15:
            stages.append(("Pre-Kami", 1.0, peak_log10 - 0.30, "Pre-Fusion", "Battle State", False))
            stages.append(("Fused with Kami", 2.0, peak_log10, "Kami Fusion", "Form", True))
            stages.append(("Light Grenade", 2.7, peak_log10 + np.log10(1.35), "1.35x Blast", "Signature Attack", False))
        elif c == "Imperfect Cell" and s == 15:
            stages.append(("Initial", 1.0, peak_log10 - 0.40, "Debut", "Battle State", False))
            stages.append(("Millions Absorbed", 2.5, peak_log10, "Post-Absorb", "Form", True))
        elif c == "Tien" and s in (15, 16):
            stages.append(("Base", 1.0, peak_log10, "1x", "Base", True))
            stages.append(("Neo Tri-Beam", 90.0, peak_log10 + np.log10(90.0), "90x Life-Force Burst", "Signature Attack", False))
        elif c == "Vegeta" and s == 16:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Super Saiyan", 50.0, base_log10 + np.log10(50.0), "50x", "Form", False))
            stages.append(("SSJ Grade 2", 90.0, peak_log10, "90x", "Form", True))
            stages.append(("Final Flash", 190.0, peak_log10 + np.log10(2.10), "2.1x Beam", "Signature Attack", False))
        elif c == "Goku" and s == 17:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("SSJ (Weakened vs Cell Jr.)", 38.0, peak_log10 - 0.12, "Drained (~76%)", "Battle State", False))
            stages.append(("Full Power SSJ", 50.0, peak_log10, "50x FP", "Form", True))
            stages.append(("Instant Kamehameha", 65.0, peak_log10 + np.log10(1.30), "1.3x Blast", "Signature Attack", False))
        elif c == "Perfect Cell" and s == 17:
            stages.append(("Perfect (Holding Back vs. Goku)", 0.5, peak_log10 - 0.30, "Holding Back (vs Goku)", "Battle State", False))
            stages.append(("Perfect (Full Power, Pre-Zenkai)", 0.90, peak_log10 - 0.048, "Full Power (Pre-Zenkai)", "Form", False))
            stages.append(("Super Perfect (Post-Self-Destruct Zenkai)", 1.0, peak_log10, "Post-Self-Destruct Zenkai", "Form", True))
        elif c == "Gohan" and s == 17:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Full Power SSJ", 50.0, base_log10 + np.log10(50.0), "50x FP", "Form", False))
            stages.append(("Injured SSJ2 (One-Arm)", 77.0, peak_log10 - 0.115, "One-Arm (~77%)", "Battle State", False))
            stages.append(("SSJ2 (Healthy Peak)", 100.0, peak_log10, "100x Peak", "Form", True))
            stages.append(("Father-Son Kamehameha", 150.0, peak_log10 + np.log10(1.50), "1.5x Finisher", "Signature Attack", False))
        elif c == "Vegeta" and s == 20:
            pre_majin_base = base_lookup.get(("Vegeta", 19), base_log10 - 0.08)
            stages.append(("Base (Pre-Majin)", 1.0, pre_majin_base, "1x Pre-Majin", "Base", False))
            stages.append(("Super Saiyan (Pre-Majin)", 50.0, pre_majin_base + np.log10(50.0), "50x Pre-Majin", "Form", False))
            stages.append(("SSJ2 (Pre-Majin)", 100.0, pre_majin_base + np.log10(100.0), "100x Pre-Majin", "Battle State", False))
            stages.append(("Majin SSJ2", 100.0, peak_log10, "Majin 100x", "Form", True))
        elif c == "Vegeta" and s == 21:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Super Saiyan", 50.0, base_log10 + np.log10(50.0), "50x", "Form", False))
            stages.append(("Majin SSJ2", 100.0, peak_log10, "Majin 100x", "Form", True))
            stages.append(("Final Atonement", 175.0, peak_log10 + np.log10(1.75), "1.75x Explosion", "Signature Attack", False))
        elif c == "Super Buu" and s == 22:
            stages.append(("Super Buu (Base)", 1.0, peak_log10, "1x Super Buu", "Form", False))
            gotenks22 = pred_lookup.get(("Gotenks", 22), peak_log10)
            gohan22 = pred_lookup.get(("Gohan", 22), peak_log10 + 0.22)
            # Buutenks (~2.1x Super Buu, clearly > Ultimate Gohan); Buuhan noticeably bigger step over Buutenks
            buutenks_l10 = max(float(np.log10(10.0 ** peak_log10 + 10.0 ** gotenks22)), gohan22 + 0.10)
            buuhan_l10 = max(float(np.log10(10.0 ** peak_log10 + 10.0 ** gohan22 + 0.35 * (10.0 ** gotenks22))), buutenks_l10 + 0.19)
            stages.append(("Buutenks (Gotenks Absorbed)", round(10.0 ** (buutenks_l10 - peak_log10), 2), buutenks_l10, "Buu + Gotenks", "Form", False))
            stages.append(("Buuhan (Gohan Absorbed)", round(10.0 ** (buuhan_l10 - peak_log10), 2), buuhan_l10, "Buu + Gohan", "Form", True))
        elif c == "Vegito" and s == 22:
            stages.append(("Base", 1.0, base_log10, "1x Base", "Base", False))
            stages.append(("Super Vegito (SSJ)", 50.0, peak_log10, "50x Potara SSJ", "Form", True))
        elif c == "Gohan" and s >= 22:
            stages.append(("Base (Z-Sword)", 1.0, base_log10, "1x Base", "Base", False))
            stages.append(("Ultimate", np.nan, peak_log10, "Potential Unleashed", "Form", True))
        elif c == "Goku" and s == 23:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            stages.append(("Super Saiyan", 50.0, base_log10 + np.log10(50.0), "50x", "Form", False))
            stages.append(("Super Saiyan 2", 100.0, base_log10 + np.log10(100.0), "100x", "Form", False))
            stages.append(("Super Saiyan 3", 400.0, peak_log10, "400x", "Form", True))
            kid_buu23 = pred_lookup.get(("Kid Buu", 23), peak_log10 + 0.08)
            stages.append(("Super Spirit Bomb", np.nan, max(peak_log10 + 0.28, kid_buu23 + 0.22), "Universe Genki", "Signature Attack", False))
        elif mult_val > 1.05:
            stages.append(("Base", 1.0, base_log10, "1x", "Base", False))
            if c == "Goku" and s == 1:
                stages.append(("Great Ape", 10.0, peak_log10, "10x", "Form", True))
            elif c == "Goku" and s == 11:
                stages.append(("Kaioken x2", 2.0, peak_log10, "2x", "Form", True))
            else:
                if mult_val >= 50.0:
                    stages.append(("Super Saiyan", 50.0, base_log10 + np.log10(50.0), "50x", "Form", mult_val < 85.0))
                if 85.0 <= mult_val <= 115.0 and c in ("Vegeta", "Future Trunks") and s == 16:
                    stages.append(("Super Saiyan (Grade 2)", 90.0, base_log10 + np.log10(90.0), "90x", "Form", mult_val < 110.0))
                    if mult_val >= 110.0:
                        stages.append(("Super Saiyan (Grade 3)", 110.0, peak_log10, "110x", "Form", True))
                else:
                    if mult_val >= 100.0 and c != "Gotenks":
                        stages.append(("Super Saiyan 2", 100.0, base_log10 + np.log10(100.0), "100x", "Form", mult_val < 400.0))
                    if mult_val >= 400.0:
                        stages.append(("Super Saiyan 3", 400.0, peak_log10, "400x", "Form", True))
        else:
            p_lbl = _peak_form_label(c, s)
            tier_lbl = "Extrapolated (No Canon #)" if c == "Semi-Perfect Cell" else "State Tier"
            stages.append((p_lbl, 1.0, peak_log10, tier_lbl, "Form" if p_lbl != "Base / Signature Form" else "Base", True))

        for order_i, (fname, mnum, flog10, mlabel, etype, is_nat_peak) in enumerate(stages, start=1):
            rows.append(
                {
                    "character_name": c,
                    "saga": saga,
                    "saga_index": s,
                    "stage_order": order_i,
                    "form_name": fname,
                    "entry_type": etype,
                    "multiplier_num": mnum,
                    "multiplier_label": mlabel,
                    "log10_power": flog10,
                    "power_level": 10.0 ** flog10,
                    "log10_lower": flog10 - half_ci,
                    "log10_upper": flog10 + half_ci,
                    "is_peak_form": is_nat_peak,
                    "is_manga_observed": is_obs,
                    "data_source": source,
                }
            )
    return pd.DataFrame(rows)


def split_train_and_extrapolate(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataset chronologically into pre-Android training and post-Frieza inference."""
    train_df = df[df["split_partition"] == "train"].copy()
    extrapolate_df = df[df["split_partition"] == "extrapolate"].copy()
    assert not train_df[train_df["base_log10_power"].notna()].empty and not extrapolate_df.empty
    assert set(train_df["saga_index"]).isdisjoint(set(extrapolate_df["saga_index"]))
    return train_df, extrapolate_df

if __name__== "__main__":
    raw_df = load_mart_table()
    feat_df = engineer_power_features(raw_df)
    train_df, extrap_df = split_train_and_extrapolate(feat_df)
    print(len(train_df), len(extrap_df))
    print(train_df[["character_name", "saga", "base_log10_power", "log10_power", "last_base_log10_filled"]].head())