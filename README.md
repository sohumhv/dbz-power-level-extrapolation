# DBZ Power Level Extrapolation

> Modeling exponential power inflation in *Dragon Ball Z* (canonical Saiyan–Frieza arcs) and extrapolating plausible post-Frieza power levels (Androids, Cell, Buu, and Dragon Ball Super) validated against canonical battle outcomes.

## Project Goals

- **Data Engineering & AI Extraction:** Scrape canonical power level tables and raw narrative battle logs, then extract structured relational battle records using Pydantic schemas and LLM structured outputs.
- **Analytics Engineering:** Load raw data into a local DuckDB warehouse (`data/dbz.duckdb`) and transform it through staging, intermediate, and mart layers using `dbt-duckdb` with automated `dbt test` quality checks.
- **Data Science & ML:** Handle multi-order-of-magnitude exponential scaling with $\log_{10}$ transformations, engineer domain features (transformation multipliers, Zenkai/training jumps, saga progression), and fit extrapolative regression models constrained by canonical battle outcomes (`Winner > Loser`), tracked via MLflow.
- **Interactive Analytics:** Serve model diagnostics, power-inflation curves, and matchup predictions in a Streamlit + Plotly app.

---

## Architecture Diagram

<!-- TODO: Add an ASCII or Mermaid architecture diagram once the pipeline is wired end-to-end -->

```mermaid
flowchart LR
    A["Wiki Tables & Battle Logs"] --> B["Python Ingestion & Pydantic AI Extract"]
    B --> C["DuckDB Warehouse (data/dbz.duckdb)"]
    C --> D["dbt (staging -> intermediate -> marts)"]
    D --> E["Feature Store & Log-Linear Extrapolation (MLflow)"]
    E --> F["Streamlit + Plotly Explorer"]
```

---

## Tech Stack

| Layer | Tools |
| :--- | :--- |
| Ingestion & Scraping | `requests`, `beautifulsoup4`, `lxml`, `pandas` |
| AI Structured Extraction | `pydantic`, `google-genai` / `openai` |
| Warehousing & Transformations | `duckdb`, `dbt-core`, `dbt-duckdb` |
| Modeling & Experiment Tracking | `numpy`, `scipy`, `scikit-learn`, `mlflow` |
| Interactive App | `streamlit`, `plotly` |

---

## Repository Structure

```text
.
├── app/
│   └── streamlit_app.py              # Interactive analytics & inference dashboard
├── data/
│   ├── raw/                          # Scraped HTML/CSV tables & raw battle text
│   ├── processed/                    # AI-extracted & cleaned intermediate datasets
│   ├── gold/                         # Exported gold feature tables / predictions
│   └── dbz.duckdb                    # Local DuckDB warehouse (gitignored)
├── dbt_project/                      # dbt-duckdb project (staging, intermediate, marts)
├── notebooks/
│   └── 01_eda_and_log_scaling.ipynb  # EDA, log10 scaling, and outlier checks
├── src/
│   ├── ingestion/
│   │   └── scrape_wiki.py            # Milestone 1: Wiki scraper
│   ├── ai_extract/
│   │   ├── schemas.py                # Milestone 2: Pydantic output schemas
│   │   └── parse_battles.py          # Milestone 2: LLM structured extraction
│   └── modeling/
│       ├── features.py               # Milestone 4: Domain feature engineering
│       └── train_extrapolate.py      # Milestone 4: Regression, ordinal check, MLflow
├── .env.example
├── .gitignore
└── requirements.txt
```

---

## Engineering Decisions

<!-- TODO: Document your trade-offs here as you build (e.g., why DuckDB over Postgres, why Ridge/log-linear over tree models for extrapolation, how you handled ambiguous battle outcomes or missing power levels). -->

- *Pending Milestone 1–5 notes...*

---

## Methodology

<!-- TODO: Explain log10 transformation, domain feature definitions, train/extrapolation split (pre-Android vs post-Frieza), and ordinal battle-consistency validation. -->

- *Pending Milestone 4 notes...*

---

## Results

<!-- TODO: Record MLflow experiment metrics (log10 RMSE, R^2, canonical battle win-rate consistency) and key extrapolated power levels with prediction intervals. -->

- *Pending Milestone 4–5 notes...*

---

## Quickstart

```bash
# 1. Activate the local Python 3.12 virtual environment
source .venv/bin/activate

# 2. Copy .env.example to .env and add your LLM API key (for Milestone 2)
cp .env.example .env

# 3. Verify dbt connection to DuckDB
cd dbt_project && dbt debug
```
