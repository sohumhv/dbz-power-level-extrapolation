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
import json
from google import genai
from google.genai import types
import time
import duckdb
import pandas as pd
from dotenv import load_dotenv
from pydantic import ValidationError

# TODO: Once you implement BattleOutcome and BattleLogBatch in schemas.py, import them:
from src.ai_extract.schemas import BattleLogBatch  # replace/extend with BattleLogBatch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
DUCKDB_PATH = PROJECT_ROOT / "data" / "dbz.duckdb"


def load_raw_battle_logs(path: Path) -> list[dict]:
    """Load raw battle logs scraped in Milestone 1."""
    return json.loads(path.read_text(encoding="utf-8"))


def extract_battles_with_llm(raw_text: str, saga_hint: str | None = None, battles_hint: list[str] | None = None) -> list[dict]:
    """Send raw battle text to an LLM and validate output against BattleLogBatch."""
    prompt = f"""Extract battle outcomes from this Dragon Ball saga plot.
Only include fights with a clear outcome. Set is_1v1_fair=False for team assists,
ambushes, injured opponents, or sacrifice wins. Set is_fodder_stomp=True for
effortless wins over minor/unnamed soldiers. Use canonical names (Goku, Piccolo,
Vegeta, Frieza, Gohan, Cell).

Saga: {saga_hint}
Battles featured: {battles_hint}
Plot text:
{raw_text}"""
    client = genai.Client()  # automatically reads GEMINI_API_KEY from .env after load_dotenv()

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=BattleLogBatch,
            temperature=0.0,  # 0.0 keeps extraction factual & consistent
        ),
    )

    try:
        batch = BattleLogBatch.model_validate_json(response.text)
        return [battle.model_dump(mode="json") for battle in batch.battles]
    except ValidationError as exc:
        print(f"Validation failed for {saga_hint}: {exc}")
        return []
        
        
def load_to_duckdb(
    power_levels_csv: Path,
    battles_csv: Path,
    db_path: Path = DUCKDB_PATH,
) -> None:
    """Load raw CSVs into DuckDB raw schema tables for dbt consumption."""
    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
        con.execute("CREATE OR REPLACE TABLE raw.raw_power_levels AS SELECT * FROM read_csv_auto(?);", [str(power_levels_csv)])
        con.execute("CREATE OR REPLACE TABLE raw.raw_battles AS SELECT * FROM read_csv_auto(?);", [str(battles_csv)])


def main() -> None:
    """Run AI battle extraction, validate records, save CSV, and load DuckDB."""
    load_dotenv()
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    _ = os.getenv("GEMINI_API_KEY")
    logs = load_raw_battle_logs(RAW_DATA_DIR / "raw_battle_logs.json")
    all_battles = []
    cache_dir = PROCESSED_DATA_DIR / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    for entry in logs:
        battles = extract_battles_with_llm(entry["plot_text"], saga_hint=entry["saga"], battles_hint=entry["battles_featured"])
        cache_path = cache_dir / f"{entry['saga'].replace(' ', '_')}.json"
        if not cache_path.exists():
            extract_battles_with_llm(...)
            cache_path.write_text(json.dumps(battles, indent=2), encoding="utf-8")
            time.sleep(4.5)
        else:
            battles = json.loads(cache_path.read_text(encoding="utf-8")
            
        )
        all_battles.extend(battles)
        print(f"{entry['saga']}: extracted {len(battles)} battles")
        time.sleep(4.5)
    battles_csv = PROCESSED_DATA_DIR / "battles_extracted.csv"
    df_battles = pd.DataFrame(all_battles)
    df_battles.to_csv(battles_csv, index=False)
    load_to_duckdb(RAW_DATA_DIR / "raw_power_levels.csv", battles_csv)
    print("Total battles:", len(df_battles))
    print(df_battles.head())
    print(f"AI extraction pipeline ready. Processed output dir: {PROCESSED_DATA_DIR}")


if __name__ == "__main__":
    main()
