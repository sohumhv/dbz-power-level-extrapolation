"""Plain-language fight record, shared by the Streamlit app and the static site."""
from __future__ import annotations

import pandas as pd

from src.modeling.train_extrapolate import _extract_battle_constraints

# Plain-language reasons for the canon fights a single per-saga number cannot order (all pre-Frieza)
MISS_REASONS: dict[tuple[int, str, str], str] = {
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


def battle_record(preds: pd.DataFrame, battles: pd.DataFrame) -> dict:
    """Count canon wins the ladder ranks the right way round and list every miss with its reason."""
    df = preds.reset_index(drop=True)
    pairs, offs, _ = _extract_battle_constraints(df, battles, ["decisive_win", "stated_superior"])
    if len(pairs) == 0:
        return {"total": 0, "correct": 0, "post_total": 0, "post_correct": 0, "misses": []}
    pr = df["log10_power_pred"].to_numpy()
    ok = (pr[pairs[:, 0]] + offs[:, 0]) > (pr[pairs[:, 1]] + offs[:, 1])
    post = df["saga_index"].to_numpy()[pairs[:, 0]] >= 13
    misses = []
    for (w, l), hit in zip(pairs, ok):
        if hit:
            continue
        rw, rl = df.iloc[w], df.iloc[l]
        key = (int(rw["saga_index"]), str(rw["character_name"]), str(rl["character_name"]))
        misses.append({"saga": str(rw["saga"]), "winner": key[1], "loser": key[2],
                       "reason": MISS_REASONS.get(key, "Situational result in the source material.")})
    return {"total": len(ok), "correct": int(ok.sum()), "post_total": int(post.sum()),
            "post_correct": int(ok[post].sum()), "misses": misses}
