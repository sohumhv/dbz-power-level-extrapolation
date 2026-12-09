"""Assert the canon invariants (.agents/rules/dbz-canon-invariants.md) against the gold CSVs.

Run after every retrain:  .venv/bin/python -m src.modeling.check_invariants
Exits non-zero if any check fails.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MAIN = pd.read_csv(ROOT / "data" / "gold" / "extrapolated_power_levels.csv")
FORMS = pd.read_csv(ROOT / "data" / "gold" / "extrapolated_form_power_levels.csv")

PEAK = {(r.character_name, int(r.saga_index)): float(r.log10_power_pred) for r in MAIN.itertuples()}
BASE = {(r.character_name, int(r.saga_index)): float(r.log10_base_pred) for r in MAIN.itertuples()}
FORM = {(r.character_name, int(r.saga_index), r.form_name): float(np.log10(r.power_level)) for r in FORMS.itertuples()}

failures: list[str] = []


def fmt(v: float) -> str:
    return f"{10 ** v:,.3g}"


def gt(a: tuple, b: tuple, label: str, src: dict = PEAK) -> None:
    """a strictly above b."""
    if a not in src or b not in src:
        failures.append(f"MISSING {label}: {a if a not in src else b}")
    elif not src[a] > src[b]:
        failures.append(f"{label}: {a} {fmt(src[a])} <= {b} {fmt(src[b])}")


def near(a: tuple, b: tuple, tol: float, label: str, src: dict = PEAK) -> None:
    """a within tol (log10) of b."""
    if a in src and b in src and abs(src[a] - src[b]) > tol:
        failures.append(f"{label}: {a} {fmt(src[a])} vs {b} {fmt(src[b])} (> {10 ** tol:.2f}x apart)")


def chain(keys: list[tuple], label: str, src: dict = PEAK) -> None:
    for a, b in zip(keys, keys[1:]):
        gt(a, b, label, src)


# 1. Official readings reproduced within 2%
obs = MAIN[MAIN["peak_log10_power_level"].notna()]
bad = obs[(obs["log10_power_pred"] - obs["peak_log10_power_level"]).abs() > np.log10(1.02)]
for r in bad.itertuples():
    failures.append(f"official reading off >2%: {r.character_name} saga {r.saga_index}")

# 2. Base never drops except Gohan (7-year rust) and Innocent Buu (fission); 2% tolerance
for ch, d in MAIN.sort_values("saga_index").groupby("character_name"):
    if ch in ("Gohan", "Innocent Buu"):
        continue
    if ch == "Master Roshi":  # two official readings disagree: 180 (MAX Power, King Piccolo Saga) vs 139 (Daizenshuu, Raditz Saga)
        continue
    b, s = d["log10_base_pred"].to_numpy(), d["saga_index"].to_numpy()
    for i in range(1, len(b)):
        if b[i] < b[i - 1] - np.log10(1.02):
            failures.append(f"base drop: {ch} saga {s[i-1]}->{s[i]} {fmt(b[i-1])} -> {fmt(b[i])}")

# 3. Saga chains from the invariants file
chain([("Frieza", 10), ("Vegeta", 10), ("Zarbon", 10), ("Dodoria", 10), ("Cui", 10)], "Namek order")
chain([("Captain Ginyu", 11), ("Recoome", 11)], "Ginyu order")
chain([("Gohan", 11), ("Krillin", 11), ("Guldo", 11)], "Ginyu order")
chain([("Goku", 13), ("Future Trunks", 13), ("Frieza", 13)], "Trunks order")
gt(("King Cold", 13), ("Vegeta", 13), "Trunks order")
chain([("Android 17", 14), ("Android 18", 14), ("Vegeta", 14), ("Goku", 14), ("Future Trunks", 14), ("Piccolo", 14)], "Androids order")
chain([("Dr. Gero", 14), ("Android 19", 14)], "Androids order")
near(("Piccolo", 15), ("Android 17", 15), np.log10(1.05), "Piccolo == Android 17")
chain([("Gohan", 17), ("Perfect Cell", 17)], "Cell Games order")
chain([("Gohan", 17, "SSJ2 (Healthy Peak)"), ("Perfect Cell", 17, "Super Perfect (Post-Self-Destruct Zenkai)")], "Cell Games forms", FORM)
chain([("Perfect Cell", 17, "Super Perfect (Post-Self-Destruct Zenkai)"), ("Gohan", 17, "Injured SSJ2 (One-Arm)"),
       ("Perfect Cell", 17, "Perfect (Full Power, Pre-Zenkai)"), ("Gohan", 17, "Full Power SSJ")], "Cell Games forms", FORM)
chain([("Perfect Cell", 17, "Perfect (Full Power, Pre-Zenkai)"), ("Goku", 17, "Instant Kamehameha"),
       ("Goku", 17, "Full Power SSJ")], "Goku's Kamehameha stays under Full Power Cell", FORM)
chain([("Goku", 17), ("Cell Jr.", 17), ("Vegeta", 17), ("Future Trunks", 17), ("Piccolo", 17)], "Cell Games order")
gt(("Goku", 17, "SSJ (Weakened vs Cell Jr.)"), ("Piccolo", 17, "Post-Time Chamber"), "Weakened Goku > Piccolo", FORM) \
    if ("Piccolo", 17, "Post-Time Chamber") in FORM else None
gt(("Goku", 18), ("Vegeta", 18), "Goku > Vegeta before Majin")
near(("Goku", 20), ("Vegeta", 20), np.log10(1.05), "Goku SSJ2 == Majin Vegeta")
chain([("Vegito", 22), ("Gohan", 22), ("Super Buu", 22)], "Fusion order")
near(("Gotenks", 22), ("Super Buu", 22), np.log10(1.25), "SSJ3 Gotenks ~= Super Buu")
ratio = 10 ** (PEAK[("Super Buu", 22)] - PEAK[("Kid Buu", 23)])
if not 1.5 <= ratio <= 2.2:
    failures.append(f"Super Buu / Kid Buu = {ratio:.2f}x (rule 1.5-2.2x)")
near(("Kid Buu", 23), ("Goku", 23), np.log10(1.3), "Kid Buu ~= Goku SSJ3")
for s in (17, 19, 20, 23):
    if ("Mr. Satan", s) in PEAK and not 15 <= 10 ** PEAK[("Mr. Satan", s)] <= 50:
        failures.append(f"Mr. Satan saga {s} outside 15-50")

if failures:
    print(f"{len(failures)} invariant failure(s):")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("All canon invariants hold.")
