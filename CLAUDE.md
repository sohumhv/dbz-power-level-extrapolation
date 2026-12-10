# Dragon Ball Z: The Complete Power Scale

Pipeline: Dragon Ball Wiki API scrape → Gemini battle extraction → DuckDB + dbt warehouse →
Ridge + Bradley-Terry model (MLflow) → gold CSVs → Streamlit app.

## Commands
- Rebuild warehouse: `cd dbt_project && ../.venv/bin/dbt build --profiles-dir .` (17 data tests must pass)
- Retrain: `.venv/bin/python -m src.modeling.train_extrapolate` (every `[optimizer]` line must say `success=True`)
- Check canon rules after retraining: `.venv/bin/python -m src.modeling.check_invariants` (must print "All canon invariants hold.")
- App: `.venv/bin/streamlit run app/streamlit_app.py` (deploy deps: `app/requirements.txt`)
- Static site: `.venv/bin/python web/build.py` writes `web/dist/` (published by `.github/workflows/pages.yml`).
  Arcs, portrait rules and the battle record are shared via `src/arcs.py`, `src/portraits.py`, `src/battle_record.py`.
- The deployed app reads only `data/gold/*.csv` and `data/dbz.duckdb`; commit them with every model change.

## Canon rules (shared with the Antigravity agent)
@.agents/rules/dbz-canon-invariants.md

The audit runbook is the `dbz-canon-audit` skill (`.agents/skills/dbz-canon-audit/SKILL.md`,
linked into `.claude/skills/`).

## Saga continuity policy (Round 4, decided Dec 2026)
- Saga boundaries follow the Dragon Ball Wiki List of Sagas. Map sagas by NAME, not number.
  Great Saiyaman = eps 200-209 / ch 421-431 and contains all pre-tournament training;
  World Tournament starts on tournament day (ep 210 / ch 432).
- A fighter is ranked only in sagas where they fight on-page in the manga
  (`UNOBSERVED_MANGA_BY_SAGA` in `src/modeling/features.py`). Other rows carry a value with no edges.
  They normally carry forward, but after a multi-year time skip, fighters who grew off-screen
  (`OFFSCREEN_GROWTH_CHARS`, currently Goku) carry backward from their next observed saga.
- Everyone is frozen from Great Saiyaman to World Tournament (same day, no training).
- Goku > Vegeta through World Tournament; Goku SSJ2 ≈ Majin Vegeta SSJ2 in Babidi (manga ch. 459).
- Separate manga canon from anime-only and guidebook claims; label inferred, cross-saga edges as
  inferred and give them low weight (e.g. post-Time Chamber Piccolo > Semi-Perfect Cell).
- Super Vegito keeps the 50x multiplier (user decision).

## Character art
- `app/assets/bodies/` overrides `app/assets/characters/`; renders must be transparent, full-body and
  era/form-accurate. Gohan wears the Great Saiyaman costume only in the Great Saiyaman Saga;
  sagas 19-21 use the adult Gohan renders.
