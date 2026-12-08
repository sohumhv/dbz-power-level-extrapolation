---
name: dbz-canon-audit
description: >-
  Runbook to refresh Dragon Ball Wiki API canon data, rebuild dbt models,
  calibrate power-scaling predictions, and audit all canonical DB/DBZ ranking
  and UI invariants. Use after editing wiki scrapers, LLM prompts, dbt SQL,
  training constraints, or app/streamlit_app.py.
---

# DBZ Canon & Pipeline Audit Skill

Execute this checklist whenever ingestion, SQL, ML calibration, or UI files change.

## Steps

1. **Refresh Wiki API Corpus & LLM Extractions (when ingestion/prompts change):**
   - Pull all canonical sagas and character `Power` pages via `.venv/bin/python -m src.ingestion.scrape_wiki`.
   - Re-extract structured comparisons using `.venv/bin/python -m src.ai_extract.parse_battles` (pass `--refresh` when prompt/wiki text changes).

2. **Rebuild & Test DuckDB/dbt Warehouse:**
   - Run `cd dbt_project && ../.venv/bin/dbt run && ../.venv/bin/dbt test` and require 100% PASS (`ERROR=0`).
   - Query `stg_power_levels`, `stg_battles`, and `mart_fighter_saga_features` to confirm 0 unmapped `saga_index` rows (`24`), 0 `*Movie*` `source_note` rows inside `is_canon_saga = true`, 0 Japanese names (`Kaiō`, `Enma-daiō`, `Saibaiman`, `Kuririn`, `Tenshinhan`, `Freeza`, `Ultimate Gohan`), `King Piccolo` absent from `saga_index >= 7`, `Perfect Cell` absent from `saga_index <= 15`, and `Kid Buu Saga` restricted to living combatants (`Kid Buu`, `Goku`, `Vegeta`, `Innocent Buu`, `Mr. Satan`).

3. **Retrain & Verify Canon Assertions:**
   - Run `.venv/bin/python -m src.modeling.train_extrapolate`.
   - Verify `Post-Frieza battle consistency == 1.000`, `Mr. Satan < 100`, `Grandpa Gohan (4) < 200`, `King Piccolo (6) > Tambourine (6)`, `Piccolo (14) < Goku (14)`, `Cell Games (17)` `Gohan (FPSSJ) < Perfect Cell (Full)` and `Goku (Weakened) < Cell Jr. <= Goku (FPSSJ)`, `Goku (SSJ2) == Majin Vegeta (SSJ2)` in `20–21`, `Post-Time Chamber` badge only in `Cell Games Saga`, `Piccolo` never decreases, and `Dabura` / non-Z-Fighters appear cleanly in `Babidi Saga` & `Majin Buu Saga`.

4. **Live UI Smoke Check:**
   - Verify `http://localhost:8501/` loads cleanly across all 3 tabs with zero tracebacks, Top-5 Z-Fighter default line chart (`max_selections=5`), character portraits in the Gradient Pillar Chart, and working `All Combatants in Subarc` vs `Z-Fighters Only` toggle.
