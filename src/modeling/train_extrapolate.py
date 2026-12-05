"""Milestone 4b: Train extrapolative log-linear models, validate ordinal battles, and log to MLflow.

Includes ONE small working MLflow syntax reference (``log_example_run``) so you can
see ``mlflow.set_experiment`` and ``mlflow.start_run`` in action. Complete the modeling,
ordinal battle validation, prediction intervals, and export steps in the TODOs.

Usage:
    python -m src.modeling.train_extrapolate
"""

from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import root_mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLD_DATA_DIR = PROJECT_ROOT / "data" / "gold"
MLRUNS_DIR = PROJECT_ROOT / "mlruns"


# ---------------------------------------------------------------------------
# WORKING REFERENCE EXAMPLE (MLflow tracking syntax)
# ---------------------------------------------------------------------------
def log_example_run(alpha: float = 1.0, dummy_rmse: float = 0.25) -> str:
    """Minimal reference showing how to track parameters and metrics with MLflow."""
    mlflow.set_tracking_uri(f"file://{MLRUNS_DIR}")
    mlflow.set_experiment("dbz-power-extrapolation")

    with mlflow.start_run(run_name="syntax-reference-only") as run:
        mlflow.log_params({"model_type": "Ridge", "alpha": alpha})
        mlflow.log_metrics({"log10_rmse": dummy_rmse})
        return run.info.run_id


# ---------------------------------------------------------------------------
# YOUR TURN: Implement training, ordinal validation, intervals & MLflow logging
# ---------------------------------------------------------------------------
def build_extrapolation_pipeline(alpha: float = 1.0) -> Pipeline:
    """Build a scikit-learn Pipeline capable of extrapolating beyond training bounds.

    TODO (Step 1):
        - Combine ``StandardScaler()`` and ``Ridge(alpha=alpha)`` (or ``HuberRegressor()``)
          inside ``Pipeline([...])``.
        - Interview check: Why can linear/Ridge models extrapolate trends to unseen
          higher ``saga_index`` values while Random Forest / Gradient Boosted Trees
          flatten out at the max seen training leaf?
    """
    raise NotImplementedError("TODO: Implement build_extrapolation_pipeline()")


def evaluate_ordinal_battle_consistency(
    predictions_df: pd.DataFrame,
    battles_df: pd.DataFrame,
) -> float:
    """Measure % of canonical battles where predicted winner > predicted loser.

    TODO (Step 2):
        1. Filter ``battles_df`` to clean 1v1 decisive wins (``is_1v1_fair == True``).
        2. Merge predicted ``log10_power_pred`` for ``winner`` and ``loser`` in the
           matching ``saga`` and ``form``.
        3. Return the fraction of matched battles where
           ``winner_pred > loser_pred`` (ordinal win-rate consistency in [0.0, 1.0]).
    """
    raise NotImplementedError("TODO: Implement evaluate_ordinal_battle_consistency()")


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
    raise NotImplementedError("TODO: Implement compute_prediction_intervals()")


def main() -> None:
    """Orchestrate feature loading, training, ordinal validation, and MLflow logging."""
    GOLD_DATA_DIR.mkdir(parents=True, exist_ok=True)
    # TODO (Step 4):
    # 1. Load & engineer features via src.modeling.features
    # 2. Fit pipeline on pre-Android data, evaluate log10 RMSE & R^2 (use TimeSeriesSplit
    #    or saga-leave-one-out CV so you don't leak later sagas into earlier folds!)
    # 3. Extrapolate post-Frieza sagas + compute prediction intervals
    # 4. Evaluate evaluate_ordinal_battle_consistency() against canonical post-Frieza battles
    # 5. Log params, metrics, sklearn model, and plots to MLflow
    # 6. Export final table to data/gold/extrapolated_power_levels.csv
    print(f"ML modeling stub ready. Gold output dir: {GOLD_DATA_DIR}")


if __name__ == "__main__":
    main()
