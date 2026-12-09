"""Milestone 4b: Train extrapolative log-linear models, validate ordinal battles, and log to MLflow.

Includes ONE small working MLflow syntax reference (``log_example_run``) so you can
see ``mlflow.set_experiment`` and ``mlflow.start_run`` in action. Complete the modeling,
ordinal battle validation, prediction intervals, and export steps in the TODOs.

Usage:
    python -m src.modeling.train_extrapolate
"""

from pathlib import Path

from src.modeling.features import (
    INTER_SAGA_YEARS,
    engineer_power_features,
    expand_form_power_levels,
    load_mart_table,
    split_train_and_extrapolate,
)
import mlflow
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
FEATURE_COLS = [
    "log_saga",
    "is_saiyan_int",
    "saiyan_x_log_saga",
    "has_prior_power",
    "last_base_log10_filled",
    "prior_major_win_rate",
]
TARGET_COL = "base_log10_power"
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


def _form_log10_multiplier(form_name: object, peak_mult_log10: float) -> float:
    """Map an extracted battle form to a log10 multiplier capped at the fighter's peak."""
    if not isinstance(form_name, str):
        return peak_mult_log10
    f = form_name.strip().lower()
    if f in {"", "base", "normal"}:
        return min(0.0, peak_mult_log10)
    if "kaioken" in f:
        return min(np.log10(4.0), peak_mult_log10)
    if "oozaru" in f or "great ape" in f or "ozaru" in f:
        return min(np.log10(10.0), peak_mult_log10)
    if "neo tri-beam" in f or "tri-beam" in f:
        return min(np.log10(90.0), peak_mult_log10)
    if "third grade" in f or "grade 3" in f:
        return min(np.log10(110.0), peak_mult_log10)
    if "second grade" in f or "grade 2" in f:
        return min(np.log10(90.0), peak_mult_log10)
    if "super saiyan 3" in f:
        return min(np.log10(400.0), peak_mult_log10)
    if "super saiyan 2" in f:
        return min(np.log10(100.0), peak_mult_log10)
    if "super saiyan" in f:
        return min(np.log10(50.0), peak_mult_log10)
    return peak_mult_log10


DOUBLE_STRENGTH_TERMS = (
    "less than half",
    "beyond him",
    "vastly exceeds",
    "50 times",
    "eclipsed",
    "could not win",
    "cannot even budge",
    "far greater",
    "no match for super buu",
    "no match for evil buu",
    "stands zero chance",
)

STOMP_TERMS = (
    "effortlessly",
    "no match",
    "completely dominates",
    "easily",
    "single hit",
    "one hit",
    "outclasses",
    "toyed with",
    "helpless",
    "far surpassed",
)


def _extract_battle_constraints(
    all_df: pd.DataFrame,
    battles_df: pd.DataFrame,
    outcome_types: list[str],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return deduplicated Nx2 (winner_idx, loser_idx), Nx2 form offsets, and N target margins."""
    idx_map = {(r["character_name"], r["saga_index"]): i for i, r in all_df.iterrows()}
    obs_map = {
        (r["character_name"], int(r["saga_index"])): bool(r["is_manga_observed"]) if "is_manga_observed" in all_df.columns else True
        for _, r in all_df.iterrows()
    }
    peak_mults = all_df["log10_form_multiplier"].to_numpy()
    clean_b = battles_df[
        battles_df["outcome_type"].isin(outcome_types)
        & (battles_df["is_1v1_fair"] == True)
    ]
    dedup: dict[tuple[int, int, float, float], float] = {}
    for _, r in clean_b.iterrows():
        wk = (r["winner"], int(r["saga_index"]))
        lk = (r["loser"], int(r["saga_index"]))
        # Cross-saga resolution when Vegeta (Grade 2, Perfect Cell 16) defeats Semi-Perfect Cell (Imperfect Cell 15)
        if lk == ("Semi-Perfect Cell", 16) and lk not in idx_map:
            lk = ("Semi-Perfect Cell", 15)
        if not obs_map.get(wk, True) or not obs_map.get(lk, True):
            continue
        if wk in idx_map and lk in idx_map:
            wi, li = idx_map[wk], idx_map[lk]
            if wi == li:
                continue
            w_off = round(_form_log10_multiplier(r.get("winner_form"), peak_mults[wi]) - peak_mults[wi], 4)
            l_off = round(_form_log10_multiplier(r.get("loser_form"), peak_mults[li]) - peak_mults[li], 4)
            # For Ultimate Gohan (Fusion/Kid Buu), non-Ultimate forms sit far below Ultimate peak
            for idx_side, fname, is_w in ((wi, r.get("winner_form"), True), (li, r.get("loser_form"), False)):
                char_s = all_df.iloc[idx_side]["character_name"]
                saga_s = int(all_df.iloc[idx_side]["saga_index"])
                fl = str(fname or "").strip().lower()
                if char_s == "Gohan" and saga_s >= 22 and "ultimate" not in fl:
                    off = -1.6 if "2" in fl else (-1.9 if "super saiyan" in fl else -3.6)
                    if is_w:
                        w_off = off
                    else:
                        l_off = off
                elif char_s == "Super Buu" and saga_s == 22:
                    # Super Buu node is Base; absorbed forms are cleanly above Base so Buutenks > Ultimate Gohan coexists with Ultimate Gohan > Super Buu Base
                    if "gohan absorbed" in fl:
                        off = 0.50
                    elif "gotenks absorbed" in fl:
                        off = 0.30
                    elif "piccolo absorbed" in fl:
                        off = 0.02
                    else:
                        off = 0.0
                    if is_w:
                        w_off = off
                    else:
                        l_off = off
                elif char_s == "Perfect Cell" and saga_s == 17 and "super perfect" not in fl:
                    # Suppressed/Full Power Perfect Cell (pre-self-destruct) sits cleanly below Super Perfect Cell Zenkai node
                    off = -0.145 if "restrained" in fl else -0.05
                    if is_w:
                        w_off = off
                    else:
                        l_off = off
            quote = str(r.get("evidence_quote", "")).lower()
            if any(t in quote for t in DOUBLE_STRENGTH_TERMS):
                margin = 0.34
            elif any(t in quote for t in STOMP_TERMS):
                margin = 0.16
            else:
                margin = 0.08
            key = (wi, li, w_off, l_off)
            dedup[key] = max(dedup.get(key, 0.0), margin)
    if not dedup:
        return np.empty((0, 2), dtype=int), np.empty((0, 2), dtype=float), np.empty((0,), dtype=float)
    pairs = np.array([(k[0], k[1]) for k in dedup], dtype=int)
    offsets = np.array([(k[2], k[3]) for k in dedup], dtype=float)
    margins = np.array(list(dedup.values()), dtype=float)
    return pairs, offsets, margins


def evaluate_ordinal_battle_consistency(
    predictions_df: pd.DataFrame,
    battles_df: pd.DataFrame,
) -> float:
    """Measure % of canonical battles where fought-form winner > fought-form loser."""
    df = predictions_df.reset_index(drop=True)
    pairs, offsets, _ = _extract_battle_constraints(df, battles_df, ["decisive_win", "stated_superior"])
    if len(pairs) == 0:
        return 0.0
    preds = df["log10_power_pred"].to_numpy()
    return float(np.mean((preds[pairs[:, 0]] + offsets[:, 0]) > (preds[pairs[:, 1]] + offsets[:, 1])))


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

# Fighters who grow off-screen during a time skip they spend unobserved
# (Goku trains in Other World for the 7 years and returns already at SSJ2/SSJ3).
OFFSCREEN_GROWTH_CHARS = {"Goku"}


def _carry_source(
    char_name: str,
    cur_i: int,
    cur_saga: int,
    prev_i: int,
    idxs: list[int],
    s_vals: list[int],
    observed_arr: np.ndarray,
) -> int:
    """Row an unobserved (non-fighting) saga row copies its Base from.

    Normally the previous saga. After a multi-year time skip (e.g. the 7 years before the
    Great Saiyaman Saga) the fighter's off-screen growth already happened, so the row
    carries BACKWARD from the next saga where they fight on-page instead
    (Goku in Great Saiyaman / World Tournament takes his Babidi Saga Base).
    Only fighters in OFFSCREEN_GROWTH_CHARS do this; everyone else (e.g. Piccolo, held
    static after the Cell Games) carries forward, which keeps them tied to a solved value.
    """
    if char_name in OFFSCREEN_GROWTH_CHARS and INTER_SAGA_YEARS.get(cur_saga, 0.0) >= 1.0:
        for j, s in zip(idxs, s_vals):
            if s > cur_saga and observed_arr[j]:
                return j
    return prev_i


def _compute_hodgerank_prior(
    n_nodes: int,
    prior: np.ndarray,
    is_train_row: np.ndarray,
    has_prior: np.ndarray,
    w_idx: np.ndarray,
    l_idx: np.ndarray,
    w_off: np.ndarray,
    l_off: np.ndarray,
    margins: np.ndarray,
    draw_pairs: np.ndarray,
    draw_offsets: np.ndarray,
    canon_arr: np.ndarray,
    canon_gaps: np.ndarray,
    static_arr: np.ndarray,
    mono_arr: np.ndarray,
) -> np.ndarray:
    """Solve weighted HodgeRank graph Laplacian for spectral initialization of unobserved nodes."""
    A = np.zeros((n_nodes, n_nodes), dtype=float)
    b = np.zeros(n_nodes, dtype=float)

    def add_diff_eq(i: int, j: int, target_diff: float, weight: float) -> None:
        A[i, i] += weight
        A[j, j] += weight
        A[i, j] -= weight
        A[j, i] -= weight
        b[i] += weight * target_diff
        b[j] -= weight * target_diff

    for wi, li, wo, lo, m in zip(w_idx, l_idx, w_off, l_off, margins):
        add_diff_eq(int(wi), int(li), float(m - (wo - lo)), 1.5)
    for (ai, bi), (ao, bo) in zip(draw_pairs, draw_offsets):
        add_diff_eq(int(ai), int(bi), float(-(ao - bo)), 6.0)
    for i2, i1 in static_arr:
        add_diff_eq(int(i2), int(i1), 0.0, 8.0)

    for i in range(n_nodes):
        if is_train_row[i]:
            w = 1e4
        elif has_prior[i] == 1:
            w = 0.50
        else:
            w = 0.25
        A[i, i] += w
        b[i] += w * prior[i]

    solved = np.linalg.solve(A, b)
    return np.where(is_train_row, prior, np.clip(solved, -1.0, 16.5))


def calibrate_with_bradley_terry(
    all_df: pd.DataFrame,
    battles_df: pd.DataFrame,
    pairs_override: np.ndarray | None = None,
    offsets_override: np.ndarray | None = None,
    margins_override: np.ndarray | None = None,
    return_std: bool = False,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Calibrate extrapolated log10 ratings via HodgeRank init + State-Space Bradley-Terry MAP.

    Combines Empirical-Bayes priors, HodgeRank graph Laplacian initialization for unseen
    entities, time-scaled state-space transitions, tight Gaussian draw precision, and
    diagonal Hessian (Laplace) posterior standard deviations when ``return_std=True``.
    """
    all_df = all_df.reset_index(drop=True)
    prior = all_df["log10_power"].fillna(all_df["log10_prior"]).to_numpy()
    is_train_row = all_df["log10_power"].notna().to_numpy()
    has_prior = all_df["has_prior_power"].to_numpy()
    idx_map = {(r["character_name"], r["saga_index"]): i for i, r in all_df.iterrows()}

    if pairs_override is None:
        pairs, offsets, margins = _extract_battle_constraints(all_df, battles_df, ["decisive_win", "stated_superior"])
    else:
        pairs = pairs_override
        offsets = offsets_override if offsets_override is not None else np.zeros((len(pairs), 2))
        margins = margins_override if margins_override is not None else np.full(len(pairs), 0.16)

    draw_pairs, draw_offsets, _ = _extract_battle_constraints(all_df, battles_df, ["draw"])
    w_idx, l_idx = pairs[:, 0], pairs[:, 1]
    w_off, l_off = offsets[:, 0], offsets[:, 1]

    saga_name_to_idx = {str(r["saga"]): int(r["saga_index"]) for _, r in all_df.iterrows()}

    def sn(saga_name: str) -> int:
        return saga_name_to_idx[saga_name]

    observed_arr = (
        all_df["is_manga_observed"].to_numpy().astype(bool)
        if "is_manga_observed" in all_df.columns
        else np.ones(len(all_df), dtype=bool)
    )

    # Continuity policy: carry-forward unobserved fighters identically; freeze everyone 18->19 (same-day WT)
    STATIC_CHARS = {"Android 16", "Android 17", "Android 18", "Chi-Chi", "Dabura", "Nail", "Shin", "Krillin", "Yamcha", "Mr. Satan", "Videl"}
    mono_pairs = []
    mono_dts: list[float] = []
    static_ties = []
    carry_pairs: list[tuple[int, int]] = []
    s_gs = sn("Great Saiyaman Saga")
    s_wt = sn("World Tournament Saga")
    for char_name, grp in all_df.groupby("character_name"):
        s_grp = grp.sort_values("saga_index")
        s_vals = s_grp["saga_index"].tolist()
        idxs = s_grp.index.tolist()
        for (s1, i1), (s2, i2) in zip(zip(s_vals, idxs), zip(s_vals[1:], idxs[1:])):
            if not observed_arr[i2]:
                carry_pairs.append((i2, _carry_source(char_name, i2, s2, i1, idxs, s_vals, observed_arr)))
                continue
            if s1 == s_gs and s2 == s_wt:
                static_ties.append((i2, i1))  # Tournament day (ep 210 / ch 432): freeze EVERYONE 18 -> 19
            elif char_name == "Gohan" and s1 == sn("Cell Games Saga") and s2 == s_gs:
                continue  # 7-year rust decline in Great Saiyaman Saga
            elif char_name == "Chi-Chi" and s2 >= s_gs:
                static_ties.append((i2, i1))  # Normal human peak (130 at 23rd WT) never scales up in Z
            elif char_name in STATIC_CHARS and s1 >= sn("Trunks Saga"):
                static_ties.append((i2, i1))
                if (char_name, s_vals[0]) != (char_name, s2) and s_vals[0] >= sn("Trunks Saga"):
                    static_ties.append((i2, idxs[0]))
            elif char_name == "Tien" and s1 >= sn("Imperfect Cell Saga"):
                static_ties.append((i2, i1))
            elif char_name == "Piccolo" and s1 >= sn("Cell Games Saga"):
                static_ties.append((i2, i1))
            elif char_name == "Innocent Buu" and s1 >= sn("Fusion Saga"):
                static_ties.append((i2, i1))  # Good Buu unchanged across Fusion -> Kid Buu
            elif char_name == "Innocent Buu" and s1 == sn("Majin Buu Saga") and s2 == sn("Fusion Saga"):
                continue  # Fat Buu splits into Evil Buu + weaker Good Buu
            elif char_name == "Shin" and s1 >= s_wt:
                static_ties.append((i2, i1))
            elif char_name == "Gohan" and s_wt <= s1 < s2 <= sn("Majin Buu Saga"):
                static_ties.append((i2, i1))  # Same ~2-day WT -> Babidi -> Majin Buu window
            else:
                mono_pairs.append((i2, i1))
                mono_dts.append(INTER_SAGA_YEARS.get(s2, 1.0))

    # Evolutionary / absorption / canon-nuance ordering within exact observed subarcs (keyed by saga name)
    canon_margins: list[tuple[int, int, float]] = []

    def add_edge(w_key: tuple[str, int], l_key: tuple[str, int], gap: float) -> None:
        wi, li = idx_map.get(w_key), idx_map.get(l_key)
        if wi is not None and li is not None and observed_arr[wi] and observed_arr[li]:
            canon_margins.append((wi, li, gap))

    # Subarc 4 (Fortuneteller Baba): Goku (~160) <= Tien Shinhan (180); Grandpa Gohan (~152, NEVER 1,390!) > Mummy > Fangs
    add_edge(("Goku", 5), ("Goku", 4), 0.04)
    add_edge(("Goku", 4), ("Goku", 3), 0.04)
    add_edge(("Goku", 3), ("Goku", 2), 0.04)
    add_edge(("Goku", 2), ("Nam", 2), 0.06)
    add_edge(("Goku", 4), ("Grandpa Gohan", 4), 0.02)
    add_edge(("Grandpa Gohan", 4), ("Bandages the Mummy", 4), 0.24)
    add_edge(("Bandages the Mummy", 4), ("Fangs the Vampire", 4), 0.12)
    # Subarc 6 (King Piccolo): Young King Piccolo (260) == Goku (260) > Drum (~210) > Tien (182) >= Roshi > Tambourine ~ Yajirobe > Cymbal
    add_edge(("King Piccolo", 6), ("Drum", 6), 0.09)
    add_edge(("Drum", 6), ("Tien", 6), 0.05)
    add_edge(("Tien", 6), ("Tambourine", 6), 0.08)
    add_edge(("Tambourine", 6), ("Cymbal", 6), 0.10)
    add_edge(("Yajirobe", 6), ("Cymbal", 6), 0.09)
    # Subarc 7 (Piccolo Jr.): Goku (~365) >= Piccolo (~355) > Kami (~305) > Mr. Popo (~280) > Tien (~245) > Cyborg Tao (210) > Krillin > Yamcha
    add_edge(("Goku", 7), ("Piccolo", 7), 0.02)
    add_edge(("Piccolo", 7), ("Kami", 7), 0.06)
    add_edge(("Kami", 7), ("Mr. Popo", 7), 0.04)
    add_edge(("Tien", 7), ("Mercenary Tao", 7), 0.06)
    add_edge(("Mercenary Tao", 7), ("Krillin", 7), 0.03)
    add_edge(("Krillin", 7), ("Yamcha", 7), 0.06)
    # Subarc 11 (Captain Ginyu Saga): Krillin (13K) & Gohan (14K) > Guldo (~11.5K); Ginyu (120K) > Jeice/Burter/Recoome (60K)
    add_edge(("Gohan", 11), ("Guldo", 11), 0.08)
    add_edge(("Krillin", 11), ("Guldo", 11), 0.05)
    add_edge(("Recoome", 11), ("Gohan", 11), 0.55)
    # Subarc 13 (Trunks Saga): Goku (SSJ) > Future Trunks (SSJ) > Mecha Frieza >= King Cold >> Vegeta (Base, no SSJ yet)
    add_edge(("Goku", 13), ("Future Trunks", 13), 0.06)
    add_edge(("Future Trunks", 13), ("Frieza", 13), 0.10)
    add_edge(("Frieza", 13), ("Frieza", 12), 0.08)  # Clear upgrade over Namek 120M -> ~145M+
    add_edge(("Frieza", 13), ("King Cold", 13), 0.04)
    add_edge(("King Cold", 13), ("Vegeta", 13), 1.30)
    add_edge(("Vegeta", 13), ("Piccolo", 13), 0.10)
    # Subarc 14 (Androids Saga): Android 17 > Android 18 >> Vegeta (SSJ) >= Goku (SSJ) > Trunks (SSJ) >> Pre-Kami Piccolo > Dr. Gero >= Android 19 > Namek Frieza (120M)
    add_edge(("Android 17", 14), ("Android 18", 14), 0.04)
    add_edge(("Android 18", 14), ("Vegeta", 14), 0.24)  # Bigger gap (~1.75x+): Android 18 easily broke SSJ Vegeta's arm
    add_edge(("Vegeta", 14), ("Goku", 14), 0.03)
    add_edge(("Goku", 14), ("Future Trunks", 14), 0.05)
    add_edge(("Future Trunks", 14), ("Piccolo", 14), 0.16)  # Pre-Kami Piccolo is quite a bit weaker than SSJ Vegeta/Goku/Trunks
    add_edge(("Goku", 14), ("Piccolo", 14), 0.21)
    add_edge(("Piccolo", 14), ("Dr. Gero", 14), 0.06)
    add_edge(("Dr. Gero", 14), ("Android 19", 14), 0.03)
    add_edge(("Android 19", 14), ("Frieza", 12), 0.08)
    add_edge(("Android 19", 14), ("Gohan", 14), 1.50)
    add_edge(("Gohan", 14), ("Krillin", 14), 0.16)
    add_edge(("Krillin", 14), ("Tien", 14), 0.03)
    add_edge(("Tien", 14), ("Yamcha", 14), 0.25)
    # Imperfect Cell Saga (ranked: Piccolo, Android 17, Android 16, Imperfect/Semi-Perfect Cell, Tien; Goku/Gohan/Vegeta/Trunks/18 carry-forward)
    s15 = sn("Imperfect Cell Saga")
    s16 = sn("Perfect Cell Saga")
    s17 = sn("Cell Games Saga")
    add_edge(("Semi-Perfect Cell", s15), ("Imperfect Cell", s15), 0.35)
    add_edge(("Semi-Perfect Cell", s15), ("Android 16", s15), 0.36)
    add_edge(("Imperfect Cell", s15), ("Android 16", s15), 0.01)  # Android 16 rivals Imperfect Cell (humans absorbed)
    add_edge(("Imperfect Cell", s15), ("Piccolo", s15), 0.13)  # Ch. 370: pre-absorption Cell beats Kamiccolo
    add_edge(("Android 16", s15), ("Piccolo", s15), 0.12)
    add_edge(("Android 17", s15), ("Tien", s15), 1.50)
    # Perfect Cell Saga (ranked: Perfect Cell, Future Trunks Grade 3, Vegeta Grade 2; Goku & Gohan unobserved in HTC)
    add_edge(("Perfect Cell", s16), ("Future Trunks", s16), 0.20)
    add_edge(("Perfect Cell", s16), ("Vegeta", s16), 0.26)
    add_edge(("Future Trunks", s16), ("Vegeta", s16), 0.03)  # Grade 3 bulk out-muscles Vegeta's Grade 2 (loses to Cell on speed, not raw power)
    # Cell Games Saga (ranked: Gohan, Cell, Goku, Cell Jr., Vegeta, Trunks, Piccolo, 16; Vegeta/Trunks/Piccolo < Goku is INFERRED)
    add_edge(("Piccolo", s17), ("Android 16", s17), 0.50)
    add_edge(("Future Trunks", s17), ("Piccolo", s17), 0.05)  # Inferred (anime/Fandom: 2nd HTC > Piccolo Post-HTC)
    add_edge(("Vegeta", s17), ("Future Trunks", s17), 0.03)
    add_edge(("Cell Jr.", s17), ("Vegeta", s17), 0.04)
    add_edge(("Goku", s17), ("Vegeta", s17), 0.08)  # Inferred ordering after 2nd HTC trips (anime/Fandom)
    add_edge(("Goku", s17), ("Cell Jr.", s17), 0.04)
    add_edge(("Perfect Cell", s17), ("Goku", s17), 0.35)  # Cell far above Goku: Goku forfeits; Super Perfect ~2.2x Full Power SSJ Goku
    add_edge(("Gohan", s17), ("Perfect Cell", s17), 0.05)  # Healthy SSJ2 Gohan > Super Perfect Cell > Perfect Cell Full
    # Great Saiyaman -> World Tournament -> Babidi -> Buu -> Fusion -> Kid Buu (mapped by saga name)
    s18, s19, s20, s21, s22, s23 = sn("Great Saiyaman Saga"), sn("World Tournament Saga"), sn("Babidi Saga"), sn("Majin Buu Saga"), sn("Fusion Saga"), sn("Kid Buu Saga")
    add_edge(("Gohan", s17), ("Gohan", s20), 0.05)  # Cell Games SSJ2 > rusty Babidi SSJ2 (wiki: weaker, not halved)
    add_edge(("Trunks", s18), ("Goten", s18), 0.03)
    add_edge(("Trunks", s19), ("Goten", s19), 0.03)
    add_edge(("Goten", s19), ("Videl", s19), 1.80)
    add_edge(("Gohan", s20), ("Shin", s20), 0.35)
    add_edge(("Dabura", s20), ("Shin", s20), 0.40)
    add_edge(("Dabura", s20), ("Gohan", s20), 0.03)
    add_edge(("Goku", s20), ("Gohan", s17), 0.20)  # Ch. 458: Goku SSJ2 > Cell Games Gohan
    add_edge(("Goku", s20), ("Dabura", s20), 0.25)
    add_edge(("Vegeta", s20), ("Dabura", s20), 0.25)
    add_edge(("Vegeta", s20), ("Gohan", s17), 0.20)
    add_edge(("Innocent Buu", s21), ("Vegeta", s21), 0.35)
    add_edge(("Innocent Buu", s21), ("Gotenks", s21), 0.45)
    add_edge(("Goku", s21), ("Innocent Buu", s21), 0.12)  # Ch. 503 / held-back SSJ3 lower bound vs Fat Buu
    add_edge(("Vegeta", s21), ("Gohan", s21), 0.24)
    add_edge(("Vegeta", s21), ("Gotenks", s21), 0.30)
    add_edge(("Innocent Buu", s21), ("Evil Buu", s22), 0.16)
    add_edge(("Evil Buu", s22), ("Innocent Buu", s22), 0.22)
    add_edge(("Innocent Buu", s22), ("Dabura", s20), 0.25)
    add_edge(("Innocent Buu", s22), ("Piccolo", s22), 0.65)
    add_edge(("Super Buu", s22), ("Innocent Buu", s21), 0.55)
    add_edge(("Super Buu", s22), ("Evil Buu", s22), 0.72)
    add_edge(("Gohan", s22), ("Gotenks", s22), 0.20)
    add_edge(("Gohan", s22), ("Super Buu", s22), 0.22)
    add_edge(("Gohan", s22), ("Gohan", s17), 1.50)
    add_edge(("Gotenks", s22), ("Super Buu", s22), -0.01)
    add_edge(("Gotenks", s22), ("Gotenks", s21), 0.55)
    add_edge(("Piccolo", s22), ("Goten", s22), 0.10)
    add_edge(("Piccolo", s22), ("Trunks", s22), 0.06)
    add_edge(("Trunks", s22), ("Goten", s22), 0.02)
    add_edge(("Vegito", s22), ("Gohan", s22), 0.85)
    add_edge(("Gohan", s22), ("Kid Buu", s23), 0.48)
    add_edge(("Super Buu", s22), ("Kid Buu", s23), 0.22)
    add_edge(("Kid Buu", s23), ("Goku", s23), 0.06)
    add_edge(("Kid Buu", s23), ("Gohan", s17), 0.80)
    add_edge(("Goku", s23), ("Innocent Buu", s23), 0.40)
    add_edge(("Innocent Buu", s23), ("Vegeta", s23), 0.06)
    add_edge(("Goku", s23), ("Vegeta", s23), 0.55)

    mono_arr = np.array(mono_pairs)
    mono_dt_arr = np.array(mono_dts, dtype=float)
    dt_smooth_w = np.clip(0.35 / np.maximum(mono_dt_arr, 0.02), 0.05, 16.0)
    # Time-aware continuity: only apply smoothness damping where characters don't have huge multi-year/Zenkai/absorption leaps
    no_giant_leap = np.isin(all_df.iloc[mono_arr[:, 0]]["character_name"].to_numpy(), ["Krillin", "Tien", "Yamcha", "Goten", "Trunks", "Gotenks", "Videl", "Piccolo", "Goku", "Vegeta"])
    dt_smooth_mask = np.where(no_giant_leap & (mono_dt_arr <= 0.15), dt_smooth_w, 0.0)
    static_arr = np.array(static_ties) if static_ties else np.empty((0, 2), dtype=int)
    canon_arr = np.array([(w, l) for w, l, _ in canon_margins], dtype=int)
    canon_gaps = np.array([g for _, _, g in canon_margins], dtype=float)

    # Special floor & form-level bounds
    vegito_idx = idx_map.get(("Vegito", 22))
    gohan22_idx = idx_map.get(("Gohan", 22))
    gohan17_idx = idx_map.get(("Gohan", 17))
    gohan18_idx = idx_map.get(("Gohan", 18))
    gotenks_idx = idx_map.get(("Gotenks", 22))
    goku_idxs = {s: idx_map.get(("Goku", s)) for s in (18, 19, 20, 21, 22)}
    veg_idxs = {s: idx_map.get(("Vegeta", s)) for s in (18, 19, 20, 22)}
    tien_cell_idxs = [idx_map.get(("Tien", s)) for s in range(15, 24) if idx_map.get(("Tien", s)) is not None]
    yamcha14_idx = idx_map.get(("Yamcha", 14))
    krillin14_idx = idx_map.get(("Krillin", 14))
    peak_mults = all_df["log10_form_multiplier"].to_numpy()

    is_human = all_df["character_name"].isin(["Krillin", "Tien", "Yamcha", "Videl", "Mr. Satan", "Spopovich", "Chi-Chi"]).to_numpy()
    reg_weights = np.where(is_human, 1.5, np.where(has_prior == 1, 0.35, 0.25))

    theta_init = _compute_hodgerank_prior(
        n_nodes=len(all_df),
        prior=prior,
        is_train_row=is_train_row,
        has_prior=has_prior,
        w_idx=w_idx,
        l_idx=l_idx,
        w_off=w_off,
        l_off=l_off,
        margins=margins,
        draw_pairs=draw_pairs,
        draw_offsets=draw_offsets,
        canon_arr=canon_arr,
        canon_gaps=canon_gaps,
        static_arr=static_arr,
        mono_arr=mono_arr,
    )
    kid_buu_idx = idx_map.get(("Kid Buu", 23))
    goku23_idx = idx_map.get(("Goku", 23))
    super_buu22_idx = idx_map.get(("Super Buu", 22))
    frieza13_idx = idx_map.get(("Frieza", 13))
    cold13_idx = idx_map.get(("King Cold", 13))
    goku13_idx = idx_map.get(("Goku", 13))
    trunks13_idx = idx_map.get(("Future Trunks", 13))
    goku17_idx = idx_map.get(("Goku", 17))
    gotenks21_idx = idx_map.get(("Gotenks", 21))
    fgohan13_idx = idx_map.get(("Future Gohan", 13))
    tien15_idx = idx_map.get(("Tien", 15))
    tien16_idx = idx_map.get(("Tien", 16))

    pt_list: list[tuple[int, float, float, bool]] = []
    eq_list: list[tuple[int, float, int, float, float, float]] = []
    iq_list: list[tuple[int, float, int, float, float, float, float]] = []

    def add_pt(idx: int | None, target: float, weight: float, is_base: bool = False) -> None:
        if idx is not None:
            pt_list.append((idx, float(target), float(weight), is_base))

    def add_eq(ia: int | None, oa: float, ib: int | None, ob: float, diff: float, weight: float) -> None:
        if ia is not None and ib is not None:
            eq_list.append((ia, float(oa), ib, float(ob), float(diff), float(weight)))

    def add_iq(ia: int | None, oa: float, ib: int | None, ob: float, margin: float, weight: float, slope: float = 12.0) -> None:
        if ia is not None and ib is not None:
            iq_list.append((ia, float(oa), ib, float(ob), float(margin), float(weight), float(slope)))

    # 1. Battles, draws, static ties, base monotonicity, canon margins
    for wi, li, wo, lo, m in zip(w_idx, l_idx, w_off, l_off, margins):
        add_iq(int(wi), float(wo), int(li), float(lo), float(m), 260.0, 12.0)
    for (ai, bi), (ao, bo) in zip(draw_pairs, draw_offsets):
        add_eq(int(ai), float(ao), int(bi), float(bo), 0.0, 150.0)
    for i2, i1 in carry_pairs:
        add_eq(int(i2), -peak_mults[i2], int(i1), -peak_mults[i1], 0.0, 4000.0)  # Exact carry-forward for unobserved manga sagas
    for i2, i1 in static_arr:
        add_eq(int(i2), 0.0, int(i1), 0.0, 0.0, 450.0)
        add_iq(int(i2), 0.0, int(i1), 0.0, 0.0, 200.0, 15.0)
    for i2, i1 in mono_arr:
        add_iq(int(i2), -float(peak_mults[i2]), int(i1), -float(peak_mults[i1]), 0.015, 250.0, 12.0)
    for w, l, g in canon_margins:
        add_iq(int(w), 0.0, int(l), 0.0, float(g), 350.0, 12.0)

    # 2. Gohan 7-year rust dip bounded strictly to mild (-0.30 .. -0.14 log10)
    # 7-year rust measured on BASE power (forms differ: SSJ2 at Cell Games, SSJ in Great Saiyaman):
    # rusty but not halved -> Base keeps ~76%-89% of the Cell Games Base
    if gohan17_idx is not None and gohan18_idx is not None:
        add_eq(gohan18_idx, -peak_mults[gohan18_idx], gohan17_idx, -peak_mults[gohan17_idx], -0.07, 600.0)  # ~85% of Cell Games Base

    # 3. Non-ki Earthlings & Early DB realistic anchors
    early_anchors = {
        ("Pilaf", 1): 12.0, ("Shu", 1): 8.0, ("Mai", 1): 8.0, ("Ox-King", 1): 35.0, ("Yamcha", 1): 9.0,  # Goku (official 10) beats Yamcha
        ("Goku", 2): 118.0, ("Nam", 2): 95.0, ("Giran", 2): 78.0, ("Krillin", 2): 64.0, ("Yamcha", 2): 62.0, ("Bacterian", 2): 34.0, ("Ranfan", 2): 24.0,
        ("Goku", 3): 152.0, ("Mercenary Tao", 3): 115.0, ("Staff Officer Black", 3): 110.0, ("General Blue", 3): 78.0, ("Sergeant Metallic", 3): 65.0, ("General White", 3): 50.0, ("Colonel Silver", 3): 40.0, ("Captain Violet", 3): 32.0, ("Commander Red", 3): 10.0, ("Krillin", 3): 68.0,
        ("Goku", 4): 162.0, ("Grandpa Gohan", 4): 152.0, ("Bandages the Mummy", 4): 85.0, ("Fangs the Vampire", 4): 80.0, ("See-Through the Invisible Man", 4): 28.0, ("Staff Officer Black", 4): 105.0, ("Krillin", 4): 74.0,  # Fangs beats Krillin at Baba's
        ("Yamcha", 4): 80.0,
        ("Drum", 6): 220.0, ("Tambourine", 6): 145.0, ("Yajirobe", 6): 148.0, ("Cymbal", 6): 115.0, ("Tien", 6): 188.0, ("Krillin", 6): 98.0, ("Chiaotzu", 6): 88.0,
        ("Goku", 7): 365.0, ("Piccolo", 7): 355.0, ("Kami", 7): 218.0, ("Mr. Popo", 7): 200.0, ("Tien", 7): 208.0, ("Krillin", 7): 192.0, ("Yamcha", 7): 165.0, ("Chiaotzu", 7): 135.0, ("King Chappa", 7): 95.0,
        # Tien 6 >= his official 180; Kami 7 <= his official 220 (Raditz/Vegeta era); Tien admits Kami ("Hero") beats him
        ("Nail", 10): 42_000.0, ("Chi-Chi", 18): 132.0, ("Videl", 18): 55.0, ("Videl", 19): 58.0, ("Spopovich", 19): 95.0,
    }
    for key_e, val_e in early_anchors.items():
        ei = idx_map.get(key_e)
        if ei is not None and not is_train_row[ei]:
            add_pt(ei, np.log10(val_e), 380.0)
    for ms_s in (17, 19, 20, 23):
        add_pt(idx_map.get(("Mr. Satan", ms_s)), np.log10(32.0), 800.0)

    # Early DB official squeezes: Tien never below his official 180 after the 22nd tournament;
    # Mercenary Tao (official 210) < Tien < Kami (Hero) <= Kami's official 220 one saga later
    ix = lambda c, si: idx_map.get((c, si))
    add_iq(ix("Tien", 6), 0.0, ix("Tien", 5), 0.0, 0.01, 900.0)
    add_eq(ix("Kami", 7), 0.0, ix("Kami", 9), 0.0, 0.0, 6000.0)
    add_iq(ix("Kami", 7), 0.0, ix("Tien", 7), 0.0, 0.006, 1500.0)
    add_iq(ix("Tien", 7), 0.0, ix("Mercenary Tao", 7), 0.0, 0.006, 1500.0)
    add_pt(ix("Yamcha", 5), np.log10(110.0), 380.0)  # lost to Tien quickly; below Jackie Chun (139)

    # 4. Krillin slightly > Tien post-Guru (12..23); Yamcha & Tien kept realistic
    for ks in range(12, 24):
        add_eq(idx_map.get(("Krillin", ks)), 0.0, idx_map.get(("Tien", ks)), 0.0, 0.04, 380.0)
    add_eq(tien16_idx, 0.0, tien15_idx, 0.0, 0.0, 30.0)
    if yamcha14_idx is not None:
        add_pt(yamcha14_idx, np.log10(1_050_000.0), 220.0)
    if krillin14_idx is not None:
        add_pt(krillin14_idx, np.log10(2_400_000.0), 380.0)
        for ks in range(15, 23):
            add_eq(idx_map.get(("Krillin", ks)), 0.0, krillin14_idx, 0.0, 0.0, 320.0)
    # Kid Trunks & Goten (INFERRED; the wiki gives no Power section): Mighty Mask (both in Base) stays below
    # Android 18, Gotenks (fusion) dwarfs them, and rusty SSJ Gohan stays ahead -> SSJ Trunks ~1.5B
    add_pt(idx_map.get(("Trunks", s18)), np.log10(1_500_000_000.0), 360.0)
    gohan18_i, trunks18_i = idx_map.get(("Gohan", s18)), idx_map.get(("Trunks", s18))
    if gohan18_i is not None and trunks18_i is not None:
        add_iq(gohan18_i, 0.0, trunks18_i, 0.0, 0.02, 200.0)
    # Shin (Supreme Kai): wiki Power section -> far stronger than Frieza (any Supreme Kai could one-shot him),
    # stronger than Kibito, afraid of Dabura (~Cell level) -> ~1B tier
    add_pt(idx_map.get(("Shin", s19)), np.log10(1_000_000_000.0), 300.0)
    add_iq(idx_map.get(("Shin", s19)), 0.0, idx_map.get(("Kibito", s20)), 0.0, 0.15, 200.0)
    for s_gt in (18, 19, 21, 22):
        add_eq(idx_map.get(("Trunks", s_gt)), 0.0, idx_map.get(("Goten", s_gt)), 0.0, 0.04, 80.0)

    # 5. Realistic Z, Android/Cell & Buu anchors (Base + Form Multipliers)
    add_pt(idx_map.get(("Guldo", 11)), np.log10(11_500.0), 350.0)
    add_pt(goku13_idx, np.log10(5_000_000.0), 320.0, is_base=True)
    # Trunks Saga Vegeta (Base, 1.5 years of space training after his Namek Zenkai) sits just under Goku's Base,
    # never below Krillin (was 1.3M < Krillin 2.3M)
    add_pt(idx_map.get(("Vegeta", 13)), np.log10(4_000_000.0), 320.0)
    add_eq(goku13_idx, 0.0, trunks13_idx, 0.0, 0.06, 220.0)
    add_pt(frieza13_idx, np.log10(155_000_000.0), 450.0)
    add_eq(frieza13_idx, 0.0, cold13_idx, 0.0, 0.05, 300.0)
    add_pt(idx_map.get(("Android 18", 14)), np.log10(430_000_000.0), 320.0)
    add_pt(idx_map.get(("Goku", 14)), np.log10(4_600_000.0), 260.0, is_base=True)
    add_pt(idx_map.get(("Piccolo", 14)), np.log10(150_000_000.0), 260.0)
    # Base Gotenks can't top Piccolo: SSJ3 is 400x and SSJ3 Gotenks ~= Super Buu, and Base never drops 21->22
    add_pt(gotenks21_idx, np.log10(420_000_000.0), 300.0)
    gotenks22_i = idx_map.get(("Gotenks", 22))
    if gotenks22_i is not None:
        add_iq(gotenks22_i, -peak_mults[gotenks22_i], gotenks21_idx, 0.0, 0.01, 1500.0)  # Time Chamber training: Base 22 >= Base 21
    for kid in ("Trunks", "Goten"):
        kid21, kid19 = idx_map.get((kid, 21)), idx_map.get((kid, 19))
        if kid21 is not None:
            add_iq(gotenks21_idx, 0.0, kid21, -peak_mults[kid21], 0.9, 300.0)  # fusion Base >> either kid's Base
        if kid21 is not None and kid19 is not None:
            add_iq(kid21, -peak_mults[kid21], kid19, -peak_mults[kid19], 0.0, 600.0)  # kids train between sagas, never regress
    add_pt(fgohan13_idx, np.log10(120_000_000.0), 260.0)
    add_eq(gotenks_idx, 0.0, super_buu22_idx, 0.0, 0.02, 480.0)
    # Enforce inferred FPSSJ parity Goku ≈ Gohan in Cell Games (ch. 398-402); Vegeta/Trunks/Piccolo < Goku inferred
    add_pt(goku17_idx, np.log10(50_000_000.0), 480.0, is_base=True)  # 50M Base -> 2.5B FPSSJ Goku
    add_eq(goku17_idx, 0.0, idx_map.get(("Cell Jr.", 17)), 0.0, 0.045, 320.0)  # Goku slightly above a Cell Jr.
    if gohan17_idx is not None and goku17_idx is not None:
        add_iq(gohan17_idx, -peak_mults[gohan17_idx] + np.log10(50.0), goku17_idx, 0.0, 0.03, 480.0)  # FPSSJ Gohan >= FPSSJ Goku
    picc17_idx = idx_map.get(("Piccolo", 17))
    veg16_idx = idx_map.get(("Vegeta", 16))
    add_pt(veg16_idx, np.log10(2_250_000_000.0), 360.0)  # 1st-HTC SSJ Grade 2 Vegeta ~2.25B (> Semi-Perfect Cell)
    add_pt(picc17_idx, np.log10(1_750_000_000.0), 480.0)  # Post-HTC Piccolo ~1.75B (inferred < weakened Goku, > Semi-Perfect Cell 15)

    # Low-weight cross-saga inferred comparisons (Piccolo 15 < Semi-Perfect Cell < Piccolo 17; hypothetical, no manga fight)
    add_iq(idx_map.get(("Semi-Perfect Cell", s15)), 0.0, idx_map.get(("Piccolo", s15)), 0.0, 0.35, 80.0)
    add_iq(picc17_idx, 0.0, idx_map.get(("Semi-Perfect Cell", s15)), 0.0, 0.15, 45.0)
    # Explicit form-level battle edge: Vegeta SSJ Grade 2 (Perfect Cell Saga 16) > Semi-Perfect Cell (15)
    add_iq(veg16_idx, 0.0, idx_map.get(("Semi-Perfect Cell", s15)), 0.0, 0.24, 350.0)

    goku21_idx, goku22_idx = idx_map.get(("Goku", s21)), idx_map.get(("Goku", s22))
    add_pt(goku21_idx, np.log10(125_000_000.0), 480.0, is_base=True)
    # Goku (20 -> 21 -> 23) smooth Base progression (22 is unobserved carry-forward from 21)
    add_eq(goku21_idx, -peak_mults[goku21_idx], idx_map.get(("Goku", s20)), -peak_mults[idx_map.get(("Goku", s20))], 0.02, 340.0)
    add_eq(goku23_idx, -peak_mults[goku23_idx], goku21_idx, -peak_mults[goku21_idx], 0.07, 340.0)
    add_eq(super_buu22_idx, 0.0, kid_buu_idx, 0.0, 0.30, 1600.0)  # Super Buu ~2.0x Kid Buu (rule: 1.5-2.2x)
    goku20_idx, veg20_idx, veg21_idx = idx_map.get(("Goku", s20)), idx_map.get(("Vegeta", s20)), idx_map.get(("Vegeta", s21))
    gohan20_idx, dab20_idx = idx_map.get(("Gohan", s20)), idx_map.get(("Dabura", s20))
    add_eq(dab20_idx, 0.0, gohan20_idx, 0.0, 0.04, 550.0)
    if goku20_idx is not None and veg20_idx is not None:
        add_eq(goku20_idx, -peak_mults[goku20_idx], veg20_idx, -peak_mults[veg20_idx], 0.0, 3000.0)  # Ch. 459: Goku SSJ2 == Majin Vegeta SSJ2
    if goku21_idx is not None and veg21_idx is not None:
        add_eq(goku21_idx, -peak_mults[goku21_idx], veg21_idx, -peak_mults[veg21_idx], 0.0, 3000.0)

    # Freeze EVERYONE shared across Great Saiyaman (18) -> World Tournament (19); keep Goku > Vegeta at 17, and Vegeta (18) < Goku (20) SSJ
    veg18_idx = idx_map.get(("Vegeta", s18))
    add_pt(veg18_idx, np.log10(5_500_000_000.0), 340.0)  # Gravity training: SSJ ~5.5B, just under Goku (gap far smaller than Gohan vs Super Perfect Cell)
    goku18_idx = idx_map.get(("Goku", s18))
    if goku18_idx is not None and veg18_idx is not None:
        add_iq(goku18_idx, 0.0, veg18_idx, 0.0, 0.02, 300.0)  # Goku still ahead before Majin (Vegeta's ch. 458 admission)
        add_iq(veg18_idx, 0.0, goku18_idx, 0.0, -0.045, 600.0)  # ...but only slightly: Vegeta >= ~90% of Goku
    picc15_idx, a17_15_idx = idx_map.get(("Piccolo", s15)), idx_map.get(("Android 17", s15))
    if picc15_idx is not None and a17_15_idx is not None:
        add_eq(picc15_idx, 0.0, idx_map.get(("Android 17", 14)), 0.0, 0.0, 4000.0)  # Kami-fused Piccolo == Android 17 (dead-even, ch. 366)
    for char_n, grp_c in all_df.groupby("character_name"):
        m18 = idx_map.get((char_n, s18))
        m19 = idx_map.get((char_n, s19))
        if m18 is not None and m19 is not None:
            add_eq(m19, -peak_mults[m19], m18, -peak_mults[m18], 0.0, 4000.0)  # Complete freeze 18 -> 19 for all characters
    add_eq(gohan20_idx, 0.0, idx_map.get(("Gohan", s19)), 0.0, 0.0, 2000.0)  # Same-day WT -> Babidi continuity
    if goku20_idx is not None:
        add_pt(goku20_idx, np.log10(120_000_000.0), 420.0, is_base=True)  # 120M Base -> 6.0B SSJ, 12.0B SSJ2 (> Cell Games Gohan ch.458, held-back SSJ3 48B ch.503)

    if vegito_idx is not None and gohan22_idx is not None:
        add_iq(vegito_idx, -peak_mults[vegito_idx], gohan22_idx, 0.0, 0.48, 40.0, 12.0)  # Base Vegito > Buuhan
        add_eq(vegito_idx, -peak_mults[vegito_idx], gohan22_idx, 0.0, 0.54, 420.0)
    a16_15_idx = idx_map.get(("Android 16", 15))
    imp15_idx = idx_map.get(("Imperfect Cell", 15))
    semi15_idx = idx_map.get(("Semi-Perfect Cell", 15))
    cell16_idx = idx_map.get(("Perfect Cell", 16))
    add_eq(imp15_idx, 0.0, a16_15_idx, 0.0, 0.01, 400.0)
    add_eq(semi15_idx, 0.0, imp15_idx, 0.0, 0.36, 480.0)  # Semi-Perfect Cell ~1.3B (extrapolated, no canon reading)
    cell17_idx = idx_map.get(("Perfect Cell", 17))
    add_eq(cell17_idx, 0.0, cell16_idx, 0.0, 0.05, 900.0)  # Perfect Cell 16 == pre-Zenkai Full Power at the Cell Games (no training between)
    add_eq(gohan17_idx, 0.0, cell17_idx, 0.0, 0.06, 900.0)  # Healthy SSJ2 Gohan (6.4B) > Super Perfect (~5.6B) >= injured Gohan (5.2B) > Full Power (~5.0B)
    add_pt(gohan17_idx, np.log10(64_000_000.0), 550.0, is_base=True)  # 64M Base -> 3.2B FPSSJ (≈ 3.0B FPSSJ Goku) -> 6.4B SSJ2 Healthy
    add_eq(gohan22_idx, 0.0, super_buu22_idx, 0.0, 0.22, 600.0)
    add_eq(kid_buu_idx, 0.0, goku23_idx, 0.0, 0.05, 1600.0)  # Kid Buu ~= Goku SSJ3 (slight edge)
    if gotenks_idx is not None and goku21_idx is not None:
        gotenks_base = full_anchor = peak_mults[gotenks_idx]
        add_eq(gotenks_idx, -peak_mults[gotenks_idx], goku21_idx, -peak_mults[goku21_idx], 0.58, 650.0)

    pt_idx = np.array([x[0] for x in pt_list], dtype=int)
    pt_val = np.array([x[1] + (peak_mults[x[0]] if x[3] else 0.0) for x in pt_list], dtype=float)
    pt_w = np.array([x[2] for x in pt_list], dtype=float)

    eq_a = np.array([x[0] for x in eq_list], dtype=int)
    eq_b = np.array([x[2] for x in eq_list], dtype=int)
    eq_target = np.array([x[4] - (x[1] - x[3]) for x in eq_list], dtype=float)
    eq_w = np.array([x[5] for x in eq_list], dtype=float)

    iq_a = np.array([x[0] for x in iq_list], dtype=int)
    iq_b = np.array([x[2] for x in iq_list], dtype=int)
    iq_margin = np.array([x[4] - (x[1] - x[3]) for x in iq_list], dtype=float)
    iq_w = np.array([x[5] for x in iq_list], dtype=float)
    iq_s = np.array([x[6] for x in iq_list], dtype=float)

    reg_anchor = np.where(has_prior == 1, prior, theta_init)
    free_mask = ~is_train_row
    mono_a, mono_b = mono_arr[:, 0], mono_arr[:, 1]
    mono_pm_a, mono_pm_b = peak_mults[mono_a], peak_mults[mono_b]

    def objective_and_grad(theta: np.ndarray) -> tuple[float, np.ndarray]:
        full = np.where(is_train_row, prior, theta)
        grad = np.zeros(len(full), dtype=float)

        # Point anchors
        pt_err = full[pt_idx] - pt_val
        loss = float(np.sum(pt_w * (pt_err ** 2)))
        np.add.at(grad, pt_idx, 2.0 * pt_w * pt_err)

        # Pairwise equalities / ratio pins
        eq_err = (full[eq_a] - full[eq_b]) - eq_target
        loss += float(np.sum(eq_w * (eq_err ** 2)))
        g_eq = 2.0 * eq_w * eq_err
        np.add.at(grad, eq_a, g_eq)
        np.add.at(grad, eq_b, -g_eq)

        # Pairwise inequalities (C^1 squared hinge: zero repulsive tail leak once satisfied!)
        viol_iq = np.maximum(0.0, iq_margin - (full[iq_a] - full[iq_b]))
        loss += float(np.sum(iq_w * (viol_iq ** 2)))
        g_iq = 2.0 * iq_w * viol_iq
        np.add.at(grad, iq_a, -g_iq)
        np.add.at(grad, iq_b, g_iq)

        # Time-gap smoothness on short inter-saga Base transitions
        mono_diff = (full[mono_a] - mono_pm_a) - (full[mono_b] - mono_pm_b)
        pos_md = np.maximum(0.0, mono_diff)
        loss += float(np.sum(dt_smooth_mask * (pos_md ** 2)))
        g_dt = 2.0 * dt_smooth_mask * pos_md
        np.add.at(grad, mono_a, g_dt)
        np.add.at(grad, mono_b, -g_dt)

        # Empirical-Bayes regularization
        reg_err = theta[free_mask] - reg_anchor[free_mask]
        loss += float(0.25 * np.sum(reg_weights[free_mask] * (reg_err ** 2)))
        grad[free_mask] += 0.5 * reg_weights[free_mask] * reg_err
        grad[is_train_row] = 0.0
        return loss, grad

    def objective(theta: np.ndarray) -> float:
        return objective_and_grad(theta)[0]

    res = minimize(objective_and_grad, theta_init.copy(), jac=True, method="L-BFGS-B", options={"maxiter": 4000, "ftol": 1e-12, "gtol": 1e-7})
    print(f"[optimizer] success={res.success} nit={res.nit} nfev={res.nfev} msg={res.message}")
    map_est = np.where(is_train_row, prior, res.x)
    # Deterministic carry projection: unobserved saga rows copy the Base of their carry source
    # (previous saga, or the next observed saga after a multi-year time skip; see _carry_source)
    for char_name, grp in all_df.groupby("character_name"):
        s_grp = grp.sort_values("saga_index")
        idxs = s_grp.index.tolist()
        s_vals = s_grp["saga_index"].tolist()
        for pos in range(1, len(idxs)):
            cur_i = idxs[pos]
            if not observed_arr[cur_i] and not is_train_row[cur_i]:
                src_i = _carry_source(char_name, cur_i, s_vals[pos], idxs[pos - 1], idxs, s_vals, observed_arr)
                map_est[cur_i] = (map_est[src_i] - peak_mults[src_i]) + peak_mults[cur_i]
    if not return_std:
        return map_est

    # Observed Fisher Information (diagonal Laplace Hessian curvature per inferred node)
    f0 = objective(res.x)
    h_eps = 1e-3
    post_std = np.zeros(len(all_df), dtype=float)
    for i in range(len(all_df)):
        if is_train_row[i]:
            continue
        x_p = res.x.copy()
        x_m = res.x.copy()
        x_p[i] += h_eps
        x_m[i] -= h_eps
        h_ii = max((objective(x_p) - 2.0 * f0 + objective(x_m)) / (h_eps ** 2), 0.25)
        post_std[i] = float(np.clip(1.0 / np.sqrt(h_ii), 0.08, 1.10))
    return map_est, post_std


def compute_battle_cv_accuracy(all_df: pd.DataFrame, battles_df: pd.DataFrame, n_splits: int = 5) -> float:
    """Evaluate out-of-sample 5-fold CV accuracy on held-out canonical battles."""
    all_df = all_df.reset_index(drop=True)
    pairs, offsets, margins = _extract_battle_constraints(all_df, battles_df, ["decisive_win", "stated_superior"])
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=42)
    fold_accs = []
    for train_idx, val_idx in kf.split(pairs):
        theta_cv = calibrate_with_bradley_terry(
            all_df,
            battles_df,
            pairs_override=pairs[train_idx],
            offsets_override=offsets[train_idx],
            margins_override=margins[train_idx],
        )
        vp, vo = pairs[val_idx], offsets[val_idx]
        fold_accs.append(float(np.mean((theta_cv[vp[:, 0]] + vo[:, 0]) > (theta_cv[vp[:, 1]] + vo[:, 1]))))
    return float(np.mean(fold_accs))


def main() -> None:
    """Orchestrate feature loading, Stage 1 Ridge + Stage 2 Bradley-Terry, and MLflow logging."""
    GOLD_DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = engineer_power_features(load_mart_table())
    train_df, extrap_df = split_train_and_extrapolate(df)

    # Stage 1: Fit Ridge regression on untransformed Base power (down-weighting wiki estimates/ranges)
    known_mask = train_df["base_log10_power"].notna().to_numpy()
    sample_weights = (
        train_df.loc[known_mask, "reading_weight"].to_numpy()
        if "reading_weight" in train_df.columns
        else np.ones(int(known_mask.sum()), dtype=float)
    )
    alpha = 3.5
    pipe = build_extrapolation_pipeline(alpha=alpha)
    pipe.fit(train_df.loc[known_mask, FEATURE_COLS], train_df.loc[known_mask, TARGET_COL], model__sample_weight=sample_weights)

    y_base_train = pipe.predict(train_df[FEATURE_COLS])
    y_base_future = pipe.predict(extrap_df[FEATURE_COLS])

    y_peak_train = y_base_train + train_df["log10_form_multiplier"].to_numpy()
    y_peak_future = y_base_future + extrap_df["log10_form_multiplier"].to_numpy()

    y_true_peak = train_df.loc[known_mask, "log10_power"].to_numpy()
    y_peak_train_known = y_peak_train[known_mask]
    lower, upper = compute_prediction_intervals(y_true_peak, y_peak_train_known, y_peak_future)
    lower_train, upper_train = compute_prediction_intervals(y_true_peak, y_peak_train_known, y_peak_train)

    train_df["log10_prior"] = y_peak_train
    train_df["log10_power_lower"] = lower_train
    train_df["log10_power_upper"] = upper_train

    extrap_df["log10_prior"] = y_peak_future
    extrap_df["log10_power_lower"] = lower
    extrap_df["log10_power_upper"] = upper

    all_preds = pd.concat([train_df, extrap_df], ignore_index=True)
    battles_df = load_mart_table("stg_battles")

    # Stage 2: Joint HodgeRank init + State-Space Bradley-Terry MAP + Laplace Credible Intervals
    theta_calibrated, laplace_std = calibrate_with_bradley_terry(all_preds, battles_df, return_std=True)
    all_preds["log10_power_pred"] = theta_calibrated
    all_preds["log10_base_pred"] = all_preds["log10_power_pred"] - all_preds["log10_form_multiplier"]
    all_preds["posterior_std_log10"] = laplace_std

    # Keep Gohan's pre-Old-Kai Z-Sword Base cleanly above Piccolo in Fusion Saga
    picc22 = all_preds.loc[(all_preds["character_name"] == "Piccolo") & (all_preds["saga_index"] == 22), "log10_power_pred"]
    if not picc22.empty:
        zsword_base = float(picc22.iloc[0]) + 0.40
        ult_mask = (all_preds["character_name"] == "Gohan") & (all_preds["saga_index"] >= 22)
        all_preds.loc[ult_mask, "log10_base_pred"] = zsword_base

    # Exact canonical CIs for observed readings; heteroscedastic 90% Laplace CIs for inferred nodes
    z_90 = float(norm.ppf(0.95))
    extrap_mask = all_preds["split_partition"] == "extrapolate"
    inferred_mask = all_preds["log10_power"].isna()
    canon_mask = ~inferred_mask
    all_preds.loc[canon_mask, "log10_power_lower"] = all_preds.loc[canon_mask, "log10_power"]
    all_preds.loc[canon_mask, "log10_power_upper"] = all_preds.loc[canon_mask, "log10_power"]
    inferred_hw = np.maximum(z_90 * laplace_std[inferred_mask], 0.12)
    all_preds.loc[inferred_mask, "log10_power_lower"] = all_preds.loc[inferred_mask, "log10_power_pred"] - inferred_hw
    all_preds.loc[inferred_mask, "log10_power_upper"] = all_preds.loc[inferred_mask, "log10_power_pred"] + inferred_hw

    csv_path = GOLD_DATA_DIR / "extrapolated_power_levels.csv"
    all_preds.to_csv(csv_path, index=False)
    forms_df = expand_form_power_levels(all_preds)
    forms_path = GOLD_DATA_DIR / "extrapolated_form_power_levels.csv"
    forms_df.to_csv(forms_path, index=False)

    extrap_out = all_preds[extrap_mask]
    all_score = evaluate_ordinal_battle_consistency(all_preds, battles_df)
    post_score = evaluate_ordinal_battle_consistency(extrap_out, battles_df[battles_df["saga_index"] >= 13])
    heldout_cv = compute_battle_cv_accuracy(all_preds, battles_df)
    rmse = root_mean_squared_error(y_true_peak, y_peak_train_known)
    r2 = r2_score(y_true_peak, y_peak_train_known)

    print(f"Ordinal battle consistency (all sagas): {all_score:.3f}")
    print(f"Post-Frieza battle consistency: {post_score:.3f}")
    print(f"5-Fold held-out battle CV accuracy: {heldout_cv:.3f}")
    print(f"Training Peak RMSE: {rmse:.3f}, R^2: {r2:.3f}")
    print(extrap_out.sort_values("log10_power_pred", ascending=False)[["character_name", "saga", "log10_base_pred", "log10_power_pred"]].head(12))

    mlflow.set_tracking_uri(f"sqlite:///{MLFLOW_DB}")
    mlflow.set_experiment("dbz-power-extrapolation")
    with mlflow.start_run(run_name="v5-battles-draws-dialogue-hybrid"):
        mlflow.log_params({"model_type": "Ridge+BradleyTerry", "alpha": alpha, "target": "base_log10_plus_multiplier"})
        mlflow.log_metrics({
            "train_rmse": rmse,
            "train_r2": r2,
            "ordinal_consistency_all": all_score,
            "ordinal_consistency_post_frieza": post_score,
            "battle_cv_accuracy": heldout_cv,
        })
        mlflow.log_artifact(str(csv_path))

if __name__ == "__main__":
    main()
