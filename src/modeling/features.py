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
    """Query a dbt mart table from the local DuckDB warehouse.

    TODO (Step 1):
        1. Connect with ``duckdb.connect(str(DUCKDB_PATH), read_only=True)``.
        2. Query ``SELECT * FROM main.<table_name>`` (verify exact schema name
           from ``dbt_project/models/marts/``) using ``con.execute(...).df()``.
        3. Return the DataFrame.
    """
    raise NotImplementedError("TODO: Implement load_mart_table()")


def engineer_power_features(df: pd.DataFrame) -> pd.DataFrame:
    """Transform raw mart columns into log-scale target and domain features.

    TODO (Step 2):
        1. Target transformation:
           Create ``log10_power = np.log10(df["power_level"])`` for rows with known
           canonical power levels (pre-Android training set).
           Think: Why does ``log10`` turn a 50x Super Saiyan multiplier into a simple
           additive shift ``+log10(50) ≈ +1.699``?
        2. Domain features to engineer:
           - ``saga_index`` (ordinal integer 0..6 representing chronological progression)
           - ``log10_form_multiplier`` (e.g., Base=0, Oozaru=log10(10), SSJ1=log10(50))
           - ``cumulative_zenkai_count`` / ``training_arc_jump``
           - ``cumulative_win_diff`` (wins minus losses prior to current saga—careful
             not to leak future battle results into earlier sagas!)
           - ``species_group`` (one-hot or target-safe categorical indicator: Saiyan, Namekian, etc.)
    """
    raise NotImplementedError("TODO: Implement engineer_power_features()")


def split_train_and_extrapolate(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataset chronologically into pre-Android training and post-Frieza inference.

    TODO (Step 3):
        - Return ``(train_df, extrapolate_df)`` filtered by ``PRE_ANDROID_SAGAS``
          and ``POST_FRIEZA_SAGAS``.
        - Assert no overlap and verify non-empty splits.
    """
    raise NotImplementedError("TODO: Implement split_train_and_extrapolate()")
