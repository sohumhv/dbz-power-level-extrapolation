# Dragon Ball Z: The Complete Power Scale

> Extrapolates power levels for 75+ characters across all 23 canon Dragon Ball and Dragon Ball Z sagas
> (Emperor Pilaf through Kid Buu). The model is trained on the official power readings that stop after
> the Frieza Saga and is constrained by canon fight outcomes from the Dragon Ball Wiki.

**Live:** [static site](https://sohumhv.github.io/dbz-power-level-extrapolation/) (always on, rebuilt on every push) ·
[interactive Streamlit app](https://dbz-power-level-extrapolation-nghehmnbbtyu7jv8albcfv.streamlit.app) (sleeps when idle)

## What It Does

- **Data engineering and AI extraction:** Scrapes the Dragon Ball Wiki API (power-level tables, saga
  stories and character Power sections) and extracts structured battle records with Gemini structured
  output, validated by Pydantic.
- **Analytics engineering:** Loads everything into DuckDB (`data/dbz.duckdb`) and models it with
  `dbt-duckdb` through staging, intermediate and mart layers, guarded by 17 data tests.
- **Data science and ML:** Models multi-order-of-magnitude growth in log10 space. Stage 1 is a Ridge
  regression on base power; Stage 2 is a Bradley-Terry / HodgeRank MAP fit to canon fight outcomes
  with Laplace uncertainty. Runs are tracked in MLflow.
- **Interactive analytics:** Serves a Streamlit + Plotly app with saga ladders, form-by-form breakdowns,
  battle consistency and a matchup explorer.

---

## Architecture

```mermaid
flowchart LR
    A["Dragon Ball Wiki API"] --> B["Python scrape + Gemini / Pydantic extraction"]
    B --> C["DuckDB (data/dbz.duckdb)"]
    C --> D["dbt: staging -> intermediate -> marts"]
    D --> E["Ridge + Bradley-Terry model (MLflow)"]
    E --> F["Gold CSVs (data/gold)"]
    F --> G["Streamlit + Plotly app"]
```

---

## Tech Stack

| Layer | Tools |
| :--- | :--- |
| Ingestion & scraping | `requests`, `beautifulsoup4`, `lxml`, `pandas` |
| AI structured extraction | `pydantic`, `google-genai` |
| Warehousing & transformations | `duckdb`, `dbt-core`, `dbt-duckdb` |
| Modeling & experiment tracking | `numpy`, `scipy`, `scikit-learn`, `mlflow` |
| Interactive app | `streamlit`, `plotly` |

---

## Repository Structure

```text
.
├── app/
│   ├── streamlit_app.py              # Dashboard: ladders, form breakdowns, matchups
│   ├── requirements.txt              # Slim runtime deps for deployment
│   └── assets/                       # Character art (bodies/ overrides characters/)
├── data/
│   ├── gold/                         # Model outputs read by the app (committed)
│   └── dbz.duckdb                    # DuckDB warehouse (committed; the app reads stg_battles)
├── dbt_project/                      # dbt-duckdb models and tests
├── notebooks/                        # EDA and log10 scaling checks
├── src/
│   ├── ingestion/                    # Wiki scraper and character-art fetchers
│   ├── ai_extract/                   # Pydantic schemas + Gemini battle extraction
│   └── modeling/
│       ├── features.py               # Form multipliers, saga timeline, manga-observation flags
│       └── train_extrapolate.py      # Two-stage model, constraints, MLflow logging
├── .agents/                          # Canon rules + audit runbook (shared by AI coding agents)
├── CLAUDE.md
└── requirements.txt                  # Full pipeline deps
```

---

## Engineering Decisions

- **DuckDB + dbt:** The warehouse is a single local file with SQL-first transformations and tests.
  The same file ships with the app.
- **Log10 space:** Power spans from about 5 (a farmer) to about 50 trillion (Super Vegito). Modeling
  log10 power makes transformation multipliers additive (SSJ = 50x, SSJ2 = 100x, SSJ3 = 400x).
- **Two stages instead of one regressor:** Official readings end in the Frieza Saga, so a pure regressor
  can't extrapolate reliably. The Bradley-Terry stage pins later sagas to who beat whom, plus sourced
  anchors and inequalities.
- **Manga-observed ranking:** A fighter is ranked only in sagas where they fight on-page in the manga.
  Otherwise their value carries over from an adjacent saga, flagged as unobserved. Anime-only and
  guidebook claims are labelled and weighted lower.
- **Continuity rules:** Saga boundaries follow the Dragon Ball Wiki's List of Sagas. Everyone is frozen
  between Great Saiyaman and World Tournament (same day). Goku outranks Vegeta until Majin Vegeta
  matches him at SSJ2 (manga ch. 459).

---

## Methodology

1. **Training split:** The 12 pre-Android sagas carry official readings and form the training set.
   The 11 sagas from Trunks to Kid Buu are extrapolated.
2. **Stage 1:** Ridge regression predicts base power from saga timing, prior power, Saiyan lineage
   and win history. Estimate-only readings get lower weight.
3. **Stage 2:** A MAP fit maximizes agreement with canon fight outcomes (decisive wins, draws and
   stated comparisons). Constraints come from form multipliers, monotone base growth and sourced
   anchors. Laplace curvature gives 90% intervals.
4. **Validation:** Ordinal battle consistency (the share of canon fights the ladder orders correctly),
   5-fold held-out battle CV and dbt data tests.

---

## Results

| Metric | Value |
| :--- | :--- |
| Canon fights where the winner is ranked stronger (all sagas) | 0.911 (112 of 123) |
| Same, after Frieza (estimated sagas) | 1.000 (52 of 52) |
| 5-fold held-out battle CV accuracy | 0.886 |
| Training peak RMSE (log10) / R² | 0.805 / 0.721 |
| dbt data tests | 17 / 17 pass |

Peak power levels:

| Fighter | Saga | Peak |
| :--- | :--- | :--- |
| Super Vegito | Fusion | ~50.1 trillion |
| Ultimate Gohan | Fusion | ~290 billion |
| Kid Buu | Kid Buu | ~76 billion |
| SSJ3 Goku | Kid Buu | ~58 billion |
| SSJ2 Goku = Majin Vegeta | Babidi | ~11.8 billion |

---

## Quickstart

```bash
source .venv/bin/activate
cp .env.example .env                 # add a Gemini API key (only needed to re-extract battles)

cd dbt_project && dbt build --profiles-dir . && cd ..
python -m src.modeling.train_extrapolate
streamlit run app/streamlit_app.py
```

To deploy on Streamlit Community Cloud, set the entrypoint to `app/streamlit_app.py`; the app installs
`app/requirements.txt`. The app only reads committed outputs, so commit the regenerated
`data/gold/*.csv` and `data/dbz.duckdb` with every model change.

---

*Fan project, not affiliated with or endorsed by the rights holders. Dragon Ball characters and artwork
© Bird Studio / Shueisha / Toei Animation. Character art is sourced from the Dragon Ball Wiki.*
