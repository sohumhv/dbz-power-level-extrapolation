---
description: Enforce DBZ canonical localization, subarc granularity, form identity, and mathematical power-scaling invariants.
---

# DBZ Power Analytics — Canon & Modeling Invariants

Apply these domain constraints to every SQL (`dbt`), feature-engineering, modeling, extraction, and Streamlit edit in this repository.

## 1. English Canonical Localization
- Normalize all Japanese/Romaji spellings at staging (`stg_power_levels.sql`, `stg_battles.sql`) and LLM prompt boundaries:
  - Characters: `King Kai` (never `Kaiō`), `King Yemma` (never `Enma-daiō`), `Saibaman` (never `Saibaiman`), `Krillin` (`Kuririn`), `Tien` (`Tenshinhan`), `Frieza` (`Freeza`), `King Piccolo` (`Piccolo Daimaō`), `Master Roshi` (`Kame-Sen’nin` / `Jackie Chun`), `Kami` (`God` / `Hero`), `Cui` (`Kewi`), `Korin` (`Karin`), `Master Shen` (`Tsuru-Sen’nin`).
  - Forms & techniques: `Great Ape` (`Ōzaru`), `Kaioken` (`Kaiō-Ken`), `Special Beam Cannon` (`Makankōsappō`), `Masenko` (`Masenkō`), `Neo Tri-Beam`, `Fat Buu` (Majin Buu Saga pre-split `Innocent Buu`) vs `Good Buu` (Fusion & Kid Buu post-split).
  - Normalize `"Mister Popo"` → `"Mr. Popo"`, `"Assistant Black"` → `"Staff Officer Black"`, `"Emperor Pilaf"` → `"Pilaf"`, `"Hero"` → `"Kami"`, and exclude dead/anonymous fodder/landmarks (`King Vegeta`, `Fire Mountain`, `Mohawked Fighter`, etc.).

## 2. Character Identity vs. Transformations
- Never split a character form or power-up state into a standalone character (`Ultimate Gohan` → `Gohan` with form `Ultimate`; `Mecha Frieza` → `Frieza`; `Majin Vegeta` → `Vegeta`; `Super Perfect Cell` → `Perfect Cell`).
- Only fusions (`Gotenks`, `Vegito`) or distinct biological/moral Buu/Cell incarnations (`Imperfect Cell`, `Semi-Perfect Cell`, `Perfect Cell`, `Innocent Buu`, `Evil Buu`, `Super Buu`, `Kid Buu`) are separate entity curves.
- Scope temporary training/milestone form badges strictly to the subarcs where they apply (`Post-Time Chamber` applies only to `Cell Games Saga`, not `Great Saiyaman` through `Kid Buu`; `Fused with Kami` applies only to `Imperfect Cell` & `Perfect Cell`).
- Exclude absorbed-Buu forms (`Gotenks Absorbed`, `Gohan Absorbed`) from 1v1 Base `Super Buu` equality/superiority constraints.

## 3. Complete Chronological Subarc Coverage (All 23 Canon Subarcs)
- Preserve all 12 pre-Android canonical subarcs (`Emperor Pilaf` → `Frieza`) AND all 11 extrapolated DBZ subarcs (`Trunks` → `Kid Buu`); never collapse Dragon Ball, Saiyan, or Namek/Frieza arcs into coarse buckets.
- Include non-Z-Fighter antagonists and key figures (`Dabura`, `Android 16/17/18/19`, `Dr. Gero`, `Frieza`, `King Cold`, `Cell`, `Buu`) in subarc rosters so they never vanish from subarc ladders.
- In `Kid Buu Saga`, all Earthlings and non-participating Z-Fighters (`Krillin`, `Tien`, `Piccolo`, `Gohan`, `Gotenks`) are dead with **zero time jump** until the final Genki Dama revival — keep active `Kid Buu Saga` combatants strictly to `Kid Buu`, `Goku`, `Vegeta`, `Innocent Buu` (Good Buu), and `Mr. Satan`.
- **Source & Dead-Entity Hygiene:**
  - Exclude non-canon movie pamphlet rows (`source_note ilike '%Movie%'`, such as *Dragon Ball Z Movie 03 Pamphlet* inflating Pilaf/RR Army) from `stg_power_levels.sql` canon training (`is_canon_saga = false`).
  - Exclude dead characters from later-saga `stated_superior` references (`King Piccolo` never appears in `Piccolo Jr. Saga`; `Raditz`/`Nappa` never appear post-Vegeta; `Perfect Cell` never appears in `Imperfect Cell Saga`; `Frieza` never appears post-Trunks).

## 4. Monotonicity, Feats & Multiplier Realism
- **Gohan rust (Great Saiyaman):** Super Saiyan only (no SSJ2 until the tournament vs Kibito); Base keeps ~80–85% of the Cell Games Base (rusty, never halved). Goku leads Vegeta in Great Saiyaman/World Tournament by less than the Gohan–Super Perfect Cell gap (Vegeta ≥ ~90% of Goku).
- **Cell Games gap (Dec 2026):** Full Power Perfect Cell ≈ 2× Full Power SSJ Goku (Goku forfeits); Perfect Cell in the Perfect Cell Saga equals his pre-Zenkai Full Power at the Cell Games (no training between). Goku's Instant Kamehameha may exceed Cell's holding-back state (it blew off his upper body) but stays below Cell's Full Power (he regenerated).
- **Official readings win over estimates:** every manga/Daizenshuu/V-Jump reading is reproduced within 2%. Video-game and movie-pamphlet numbers never count as official (Ginyu Force stays at the calculated 60,000). Anime-only scouter readings are non-canon, except Piccolo's 1,480 second Special Beam Cannon, kept as a Signature Attack like Goku's 924 Kamehameha. `src/modeling/check_invariants.py` asserts these rules after every retrain.
- **Non-decreasing progression:** Enforce monotone progression on **Base** power (so multipliers `2×`, `4×`, `10×`, `50×`, `90× Neo Tri-Beam`, `100×`, `400×` drive peak jumps cleanly without cascading Base inflation into quintillions). Only `Gohan` (7-year peace slump `Cell Games → Great Saiyaman`) and `Innocent Buu` (the `Fat Buu → Evil Buu + Good Buu` fission in `Fusion Saga`) may drop across consecutive subarcs. All other continuous characters stay strictly non-decreasing (`>= 0`).
- **Tight draw matching:** Canonically dead-even fights (`SSJ2 Goku == Majin Vegeta SSJ2` in `Babidi Saga`, `Piccolo == Android 17` in `Imperfect Cell`, `SSJ3 Gotenks == Super Buu` in `Fusion Saga`) must match closely, not diverge by 2×+.
- **Cumulative multipliers (`YyaT6x6cSeI` / `rdKsk2TmmAI`):** Never compress SSJ (`50×`), SSJ2 (`100×`), SSJ3 (`400×`), or `Ultimate` (`Potential Unleashed`) into flat tiers; use Wiki API canon stories & character Power sections as ground truth before speculative fan charts.
- **Non-Ki Earthlings & Early DB Bounds:**
  - Never let `log_saga` Ridge trend inflate non-ki Earthlings (`Mr. Satan < 100`, strictly `~15–50`; `Videl`/`Spopovich` bounded to peak-human/early-ki tiers).
  - Early Dragon Ball (`Sagas 1–7`): Anchor `Grandpa Gohan (Baba)` near Baba `Goku` (`~115–156`, never > 22nd Budokai `180`); enforce `King Piccolo (Old ~220 / Young 260) > Drum (~200–210) > Yajirobe (~140–170) ~ Tambourine (~140–170)` (marking `Tambourine > Goku` as fatigued/non-peak).
- **Subarc & Attack Separation Invariants:**
  - Keep `Tien (Neo Tri-Beam)` and other life-force/ki burst attacks (`Special Beam Cannon`, `Final Flash`, `Father-Son Kamehameha`, `Super Spirit Bomb`) modeled as **`Signature Attack` (`is_peak_form = False`)** so burst blasts appear in Forms/Chronological views without elevating a fighter's base/peak combat tier above opponents who would dominate them in normal combat.
- **Anchor feats:**
  - `Namek Saga` vs `Captain Ginyu Saga`: `King Vegeta` is dead before DBZ and excluded; ALL Ginyu Force fights (`Guldo < Krillin < Gohan < Recoome/Burter/Jeice < Captain Ginyu < Goku Base 90,000 / Kaioken x2 180,000 < Vegeta 250,000 < Frieza 530,000`) belong in `Captain Ginyu Saga`, leaving `Namek Saga` led cleanly by `Frieza (530,000)` > `Vegeta (24,000)` > `Zarbon (23,000)` > `Dodoria (22,000)` > `Cui (18,000)`.
  - `Trunks Saga`: `Goku (SSJ) > Future Trunks (SSJ) > Mecha Frieza (> 120M Namek Peak) >= King Cold >> Vegeta (Base)` without exaggerating Goku–Trunks or Frieza–Cold gaps.
  - `Androids Saga`: `Android 17 > Android 18 >> SSJ Vegeta ≥ SSJ Goku > SSJ Future Trunks >> Pre-Kami Piccolo > Dr. Gero ≥ Android 19 > Namek Frieza (120M) >> Gohan > Tien ≥ Krillin >> Yamcha`.
  - `Imperfect / Perfect Cell`: Healthy `Goku (SSJ)` > `Future Trunks (SSJ)` in `Imperfect Cell`; `Piccolo (Fused w/ Kami)` == `Android 17` (dead-even, ch. 366); `Imperfect Cell` peak tagged `Millions Absorbed`; `Tien` maintains a multi-million Base while `Neo Tri-Beam` (`~90×`) is tracked strictly as a `Signature Attack` (`is_peak_form = False`).
  - `Cell Games Saga`: `Father-Son Kamehameha > Healthy SSJ2 Gohan > Super Perfect Cell >= Injured SSJ2 Gohan > Perfect Cell (Full Power) >> Full Power SSJ Gohan >= Full Power SSJ Goku >= Cell Jr. > SSJ Vegeta >= SSJ Future Trunks > Weakened SSJ Goku > Piccolo`.
  - `Buu → Kid Buu`: Strict **`1:1` parity** between `Goku (SSJ2)` and `Majin Vegeta (SSJ2)` in `Babidi` & `Majin Buu` (`Base_Goku == Base_Vegeta_Majin`); untrained `Gotenks (Base)` < `Majin Vegeta (SSJ2)` and never above his own Fusion Saga Base (SSJ3 is 400× and SSJ3 Gotenks ≈ Super Buu, so Base Gotenks sits just under Piccolo; the old "> Piccolo" inference was dropped, Dec 2026); `Fat Buu` splits into `Evil Buu > Good Buu > non-SSJ3 Z-Fighters`; `Super Buu` includes `Buutenks (Gotenks Absorbed)` and `Buuhan (Gohan Absorbed)`; `Super Vegito` >> `Buuhan` > `Buutenks` > `Gohan (Ultimate)` > `SSJ3 Gotenks` ≈ `Super Buu`; `Super Buu` exceeds `Kid Buu` by a **modest `~1.5x–2.2x` margin** (never astronomical), with `Kid Buu` ≈ `Goku (SSJ3)`.

## 5. UI Readability Rules
- Progression line chart defaults to the **top 5 strongest Z-Fighters** (`max_selections=5`) with clean readable labels (no overlapping text pileups).
- Gradient pillar bar chart uses **official high-resolution transparent-background full/upper-body renders** matched to each saga & form (`preserveAspectRatio="xMidYMax meet"`, overlaid directly atop/across pillars rather than small cropped circles), caps each ladder view at **5 entries per page** with directional `◀ Prev 5 (Lower)` / `Next 5 (Higher) ▶` (or `Earlier` / `Later`) pagination, supports Subarc / Selected Fighters / Single-Character Career / Side-by-Side Comparison modes, and is styled with authentic DBZ typography and Dragon Ball 4-Star / orange aura theming.
