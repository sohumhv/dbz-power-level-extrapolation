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

# Canonical saga progression order for temporal/arc-index splitting
PRE_ANDROID_SAGAS = ["Dragon Ball", "Saiyan Saga", "Frieza Saga"]
POST_FRIEZA_SAGAS = ["Androids Saga", "Cell Saga", "Majin Buu Saga", "Dragon Ball Super"]


def load_mart_table(table_name: str = "mart_fighter_saga_features") -> pd.DataFrame:
    """Query a dbt mart table from the local DuckDB warehouse."""
    if not table_name.isidentifier():
        raise ValueError(f"Invalid table name: {table_name}")
    with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
        return con.execute(f"SELECT * FROM main.{table_name}").df()


def engineer_power_features(df: pd.DataFrame) -> pd.DataFrame:
    """Transform raw mart columns into log-scale target and domain features."""
    df = df.copy()
    df = df[df["character_name"] != "Gogeta"].copy()
    df["log10_power"] = df["peak_log10_power_level"]
    df["has_prior_power"] = df["last_known_log10_power"].notna().astype(int)
    df["last_known_log10_filled"] = df["last_known_log10_power"].fillna(0.0)
    df["is_saiyan_int"] = df["is_saiyan_lineage"].astype(int)

    # Strictly official transformation multipliers (Manga / Daizenshuu 7 / Super Exciting Guide)
    form_multipliers = {
        ("Goku", 1): 10.0,            # Oozaru (10x)
        ("Goku", 2): 4.0,             # Kaioken x4 (4x)
        ("Vegeta", 2): 10.0,          # Oozaru (10x)
        ("Goku", 3): 50.0,            # Super Saiyan (50x)
        ("Frieza", 3): 120_000_000 / 530_000,  # Final Form 100% vs First Form
        ("Vegeta", 4): 50.0,          # Super Saiyan (50x)
        ("Future Trunks", 4): 50.0,   # Super Saiyan (50x)
        ("Goku", 5): 50.0,            # Super Saiyan (50x)
        ("Vegeta", 5): 50.0,          # Super Saiyan (50x)
        ("Future Trunks", 5): 50.0,   # Super Saiyan (50x)
        ("Gohan", 5): 100.0,          # Super Saiyan 2 (100x)
        ("Goku", 6): 400.0,           # Super Saiyan 3 (400x)
        ("Vegeta", 6): 100.0,         # Super Saiyan 2 (100x)
        ("Gohan", 6): 100.0,          # Super Saiyan 2 (100x)
        ("Goten", 6): 50.0,           # Super Saiyan (50x)
        ("Trunks", 6): 50.0,          # Super Saiyan (50x)
        ("Gotenks", 6): 400.0,        # Super Saiyan 3 (400x)
        ("Vegito", 6): 50.0,          # Super Saiyan (50x)
    }
    df["log10_form_multiplier"] = [
        np.log10(form_multipliers.get((c, s), 1.0))
        for c, s in zip(df["character_name"], df["saga_index"])
    ]
    return df


def split_train_and_extrapolate(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataset chronologically into pre-Android training and post-Frieza inference."""
    train_df = df[(df["split_partition"] == "train") & (df["log10_power"].notna())].copy()
    extrapolate_df = df[df["split_partition"] == "extrapolate"].copy()
    assert not train_df.empty and not extrapolate_df.empty
    assert set(train_df["saga_index"]).isdisjoint(set(extrapolate_df["saga_index"]))
    return train_df, extrapolate_df

if __name__== "__main__":
    raw_df = load_mart_table()
    feat_df = engineer_power_features(raw_df)
    train_df, extrap_df = split_train_and_extrapolate(feat_df)
    print(len(train_df), len(extrap_df))
    print(train_df[["character_name", "saga", "log10_power", "last_known_log10_filled"]].head())