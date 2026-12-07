"""Milestone 4b: Train extrapolative log-linear models, validate ordinal battles, and log to MLflow.

Includes ONE small working MLflow syntax reference (``log_example_run``) so you can
see ``mlflow.set_experiment`` and ``mlflow.start_run`` in action. Complete the modeling,
ordinal battle validation, prediction intervals, and export steps in the TODOs.

Usage:
    python -m src.modeling.train_extrapolate
"""

from pathlib import Path

from src.modeling.features import engineer_power_features, load_mart_table, split_train_and_extrapolate
import mlflow
import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import root_mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from scipy.stats import norm
FEATURE_COLS = [
    "saga_index",
    "is_saiyan_int",
    "has_prior_power",
    "last_known_log10_filled",
    "prior_major_win_differential",
    "prior_major_win_rate",
    "log10_form_multiplier",
]
TARGET_COL = "log10_power"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLD_DATA_DIR = PROJECT_ROOT / "data" / "gold"
MLFLOW_DB = PROJECT_ROOT / "mlflow.db"

# ---------------------------------------------------------------------------
# YOUR TURN: Implement training, ordinal validation, intervals & MLflow logging
# ---------------------------------------------------------------------------
def build_extrapolation_pipeline(alpha: float = 1.0) -> Pipeline:
    """Build a scikit-learn Pipeline capable of extrapolating beyond training bounds."""
    return Pipeline([
        ("scaler", StandardScaler()),
        ("model", Ridge(alpha=alpha)),
    ])


def evaluate_ordinal_battle_consistency(
    predictions_df: pd.DataFrame,
    battles_df: pd.DataFrame,
) -> float:
    """Measure % of canonical battles where predicted winner > predicted loser."""
    clean = battles_df[(battles_df["outcome_type"] == "decisive_win") & (battles_df["is_1v1_fair"] == True)].copy()
    lookup = predictions_df[["character_name", "saga_index", "log10_power_pred"]]
    merged = clean.merge(
    lookup.rename(columns={"character_name": "winner", "log10_power_pred": "winner_pred"}),
    on=["winner", "saga_index"],
    how="inner",
    )
    merged = merged.merge(
    lookup.rename(columns={"character_name": "loser", "log10_power_pred": "loser_pred"}),
    on=["loser", "saga_index"],
    how="inner",
    )
    if merged.empty: return 0.0
    return float((merged["winner_pred"] > merged["loser_pred"]).mean())


def compute_prediction_intervals(
    y_true: np.ndarray,
    y_pred_train: np.ndarray,
    y_pred_future: np.ndarray,
    confidence: float = 0.90,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute lower and upper prediction bounds in log10 space.

    TODO (Step 3):
        - Hint: Use ``scipy.stats.norm.ppf((1 + confidence) / 2)`` and the
          residual standard error on the training set (or leverage-adjusted
          linear regression prediction intervals) to return ``(lower_log10, upper_log10)``.
        - Remember to convert back to raw scale only at display time via ``10 ** val``.
    """
    residuals = y_true - y_pred_train
    rse = np.sqrt(np.sum(residuals ** 2) / max(len(y_true) - 2, 1))  # avoid div by zero
    z = norm.ppf((1 + confidence) / 2)
    return y_pred_future - z * rse, y_pred_future + z * rse

def main() -> None:
    """Orchestrate feature loading, training, ordinal validation, and MLflow logging."""
    GOLD_DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = engineer_power_features(load_mart_table())
    train_df, extrap_df = split_train_and_extrapolate(df)
    pipe = build_extrapolation_pipeline(alpha=1.0)
    pipe.fit(train_df[FEATURE_COLS], train_df[TARGET_COL])
    y_pred_train = pipe.predict(train_df[FEATURE_COLS])
    y_pred_future = pipe.predict(extrap_df[FEATURE_COLS])
    lower, upper = compute_prediction_intervals(train_df[TARGET_COL].to_numpy(), y_pred_train, y_pred_future)
    lower_train, upper_train = compute_prediction_intervals(train_df[TARGET_COL].to_numpy(), y_pred_train, y_pred_train)
    train_df["log10_power_pred"] = y_pred_train
    train_df["log10_power_lower"] = lower_train
    train_df["log10_power_upper"] = upper_train
    extrap_df["log10_power_pred"] = y_pred_future
    extrap_df["log10_power_lower"] = lower
    extrap_df["log10_power_upper"] = upper
    all_preds = pd.concat([train_df, extrap_df], ignore_index=True)
    csv_path = GOLD_DATA_DIR / "extrapolated_power_levels.csv"
    all_preds.to_csv(csv_path, index=False)
    battles_df = load_mart_table("stg_battles")
    all_score = evaluate_ordinal_battle_consistency(all_preds, battles_df)
    post_score = evaluate_ordinal_battle_consistency(extrap_df, battles_df[battles_df["saga_index"] >= 4])
    rmse = root_mean_squared_error(train_df[TARGET_COL], y_pred_train)
    r2 = r2_score(train_df[TARGET_COL], y_pred_train)
    print(f"Ordinal battle consistency (all sagas): {all_score:.3f}")
    print(f"Post-Frieza battle consistency: {post_score:.3f}")
    print(f"Training RMSE: {rmse:.3f}, R^2: {r2:.3f}")
    print(extrap_df.sort_values("log10_power_pred", ascending=False)[["character_name", "saga", "log10_power_pred", "log10_power_lower", "log10_power_upper"]].head(12))
    mlflow.set_tracking_uri(f"sqlite:///{MLFLOW_DB}")
    mlflow.set_experiment("dbz-power-extrapolation")
    with mlflow.start_run(run_name="v2-official-multipliers"):
        mlflow.log_params({"model_type": "Ridge", "alpha": 1.0})
        mlflow.log_metrics({"train_rmse": rmse, "train_r2": r2, "ordinal_consistency_all": all_score, "ordinal_consistency_post_frieza": post_score})
        mlflow.log_artifact(str(csv_path))

if __name__ == "__main__":
    main()
