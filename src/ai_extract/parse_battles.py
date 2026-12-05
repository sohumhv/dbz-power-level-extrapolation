"""Milestone 2b: AI-powered structured extraction of unstructured battle logs.

Pipeline role:
    Reads raw narrative battle descriptions from ``data/raw/``, invokes an LLM
    with structured JSON output constrained to your Pydantic schema from
    ``src/ai_extract/schemas.py``, and persists validated relational records to
    ``data/processed/battles_extracted.csv`` (and optionally ``data/dbz.duckdb``).

Usage:
    python -m src.ai_extract.parse_battles
"""

import os
from pathlib import Path

import duckdb
import pandas as pd
from dotenv import load_dotenv
from pydantic import ValidationError

# TODO: Once you implement BattleOutcome and BattleLogBatch in schemas.py, import them:
from src.ai_extract.schemas import FighterPowerEntry  # replace/extend with BattleLogBatch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
DUCKDB_PATH = PROJECT_ROOT / "data" / "dbz.duckdb"


def load_raw_battle_logs(path: Path) -> list[dict]:
    """Load raw battle logs scraped in Milestone 1.

    TODO (Step 1):
        - Read JSON/JSONL or CSV from ``path`` (e.g., ``json.loads`` or ``pd.read_csv``).
        - Return a list of battle log records/chunks to send to the LLM.
    """
    raise NotImplementedError("TODO: Implement load_raw_battle_logs()")


def extract_battles_with_llm(raw_text: str, saga_hint: str | None = None) -> list[dict]:
    """Send raw battle text to an LLM and validate output against BattleLogBatch.

    TODO (Step 2):
        1. Load API key via ``load_dotenv()`` and ``os.getenv("GEMINI_API_KEY")``
           (or ``OPENAI_API_KEY``).
        2. Write a crisp system prompt instructing the model to extract ONLY explicit
           canonical 1v1 or clear battle outcomes and NOT invent power levels.
        3. Use structured outputs:
           - Gemini (`google-genai`):
             ``client = genai.Client()``
             ``response = client.models.generate_content(model="gemini-2.5-flash", contents=..., config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=BattleLogBatch))``
           - Or OpenAI (`openai`):
             ``client.beta.chat.completions.parse(model="gpt-4o-mini", messages=..., response_format=BattleLogBatch)``
        4. Validate with ``BattleLogBatch.model_validate_json(...)`` inside a
           ``try ... except ValidationError`` block so bad chunks log & skip safely.
    """
    raise NotImplementedError("TODO: Implement extract_battles_with_llm()")


def load_to_duckdb(
    power_levels_csv: Path,
    battles_csv: Path,
    db_path: Path = DUCKDB_PATH,
) -> None:
    """Load raw CSVs into DuckDB raw schema tables for dbt consumption.

    TODO (Step 3):
        1. Open ``with duckdb.connect(str(db_path)) as con:``
        2. Create a ``raw`` schema: ``CREATE SCHEMA IF NOT EXISTS raw;``
        3. Load CSVs cleanly using DuckDB's ``read_csv_auto``:
           ``CREATE OR REPLACE TABLE raw.raw_power_levels AS SELECT * FROM read_csv_auto(?);``
           ``CREATE OR REPLACE TABLE raw.raw_battles AS SELECT * FROM read_csv_auto(?);``
    """
    raise NotImplementedError("TODO: Implement load_to_duckdb()")


def main() -> None:
    """Run AI battle extraction, validate records, save CSV, and load DuckDB."""
    load_dotenv()
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    # TODO (Step 4): Wire load_raw_battle_logs -> extract_battles_with_llm ->
    # save to data/processed/battles_extracted.csv -> call load_to_duckdb().
    _ = os.getenv("GEMINI_API_KEY")
    print(f"AI extraction pipeline ready. Processed output dir: {PROCESSED_DATA_DIR}")


if __name__ == "__main__":
    main()
