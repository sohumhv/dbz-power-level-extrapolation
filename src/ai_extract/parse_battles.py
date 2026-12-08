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
from google.genai.errors import APIError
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


def _call_gemini_batch(prompt: str, tag: str) -> list[dict]:
    """Invoke Gemini with structured BattleLogBatch output and retry handling."""
    client = genai.Client()  # automatically reads GEMINI_API_KEY from .env after load_dotenv()
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=BattleLogBatch,
                    temperature=0.0,
                ),
            )
            break
        except APIError as exc:
            if attempt == 3:
                raise
            print(f"API error for {tag} ({exc}), retrying in 10s...")
            time.sleep(10)

    try:
        batch = BattleLogBatch.model_validate_json(response.text)
        return [battle.model_dump(mode="json") for battle in batch.battles]
    except ValidationError as exc:
        print(f"Validation failed for {tag}: {exc}")
        return []


def extract_battles_with_llm(raw_text: str, saga_hint: str | None = None, battles_hint: list[str] | None = None) -> list[dict]:
    """Send full canon Dragon Ball Wiki story text to the LLM and validate against BattleLogBatch."""
    prompt = f"""Extract ALL canonical power comparisons from this Dragon Ball / DBZ saga story text from the Dragon Ball Wiki API, including:
1. Decisive 1v1 or solo wins (outcome_type="decisive_win").
2. Even / stalemate fights before interruption (outcome_type="draw", e.g., Piccolo vs. Android 17, SSJ3 Gotenks vs. Super Buu, Majin Vegeta vs. SSJ2 Goku, Gohan vs. Dabura, Goku vs. Piccolo Jr.) — set is_1v1_fair=True.
3. Interrupted / team fights where one side won only via outside help, illness, ambush, or sacrifice (outcome_type="team_assist" or "interrupted", is_1v1_fair=False — e.g., Android 19 vs Heart-Virus Goku, Piccolo vs pre-absorption Imperfect Cell, Goku vs Cell Games Perfect Cell, Goku vs Raditz).
4. Explicit dialogue, feat, or narrator power comparisons (outcome_type="stated_superior", is_1v1_fair=True).

Critical Canon & Relative-Scaling Rules:
- Split multi-phase fights whenever form or 1v1 fairness changes.
- Keep Ultimate Gohan unified as winner/loser="Gohan" with form="Ultimate" (NEVER create a separate "Ultimate Gohan" character).
- Trunks Saga: Goku (Super Saiyan, blocking Trunks' sword with 1 finger) > Future Trunks (Super Saiyan) > Mecha Frieza & King Cold. Vegeta had NOT unlocked Super Saiyan yet in Trunks Saga (Vegeta = "Base").
- Androids Saga: Dr. Gero ("Dr. Gero", NOT "Android 20") & Android 19 are stronger than Namek Frieza and easily stomp Yamcha, while weaker than Healthy SSJ Vegeta, SSJ Goku, SSJ Future Trunks, and Post-3-Year Piccolo.
- Imperfect / Perfect Cell Saga: Tien holding Semi-Perfect Cell back repeatedly with Neo Tri-Beam ("Tien", form="Neo Tri-Beam") is a major feat; Piccolo (Fused with Kami) matches/slightly edges Android 17; Android 16 == Imperfect Cell (post-absorptions).
- Babidi / Buu / Fusion / Kid Buu: Gohan is slightly rusty vs Cell Games SSJ2; Untrained Gotenks ("Base") > Piccolo; Super Buu > Innocent Buu; Ultimate Gohan ("Gohan", "Ultimate") >> SSJ3 Gotenks & Super Buu; Vegito >> Ultimate Gohan.
- Use English canonical names EVERYWHERE: King Kai (not Kaio), King Yemma (not Enma Daio), Saibaman (not Saibaiman), Krillin (not Kuririn), Tien (not Tenshinhan), Frieza (not Freeza), Master Roshi (not Jackie Chun), Kami (not Hero), Mercenary Tao, King Piccolo.
- Skip anime-only filler/gag characters (Caroni, Pirozhki, Bank Robbers, Jewel, Killa, Pintar, Idasa, Ikose, etc.) and skip DB Super/GT/Daima/movies.
- Set `saga` cleanly to the matching canonical arc: "{saga_hint}".
- Set is_fodder_stomp=True only for effortless wins over minor soldiers/fodder.

Saga: {saga_hint}
Battles featured: {battles_hint}
Canonical story text:
{raw_text}"""
    return _call_gemini_batch(prompt, saga_hint or "Saga")


def extract_character_comparisons_with_llm(character_name: str, power_text: str) -> list[dict]:
    """Extract canon DB/DBZ stated power comparisons across all 23 sagas from a character's Wiki Power section."""
    prompt = f"""Extract canonical Dragon Ball through Dragon Ball Z (Emperor Pilaf Saga through Kid Buu Saga — ALL 23 canon subarcs) power scaling comparisons from {character_name}'s Dragon Ball Wiki Power section.
Include ONLY explicit manga / Daizenshuu / canon story statements about relative power between specific fighters/forms (skip Dragon Ball Super, GT, Daima, movies, and video games!).

Each extracted record MUST set `saga` to one of the 23 canonical subarcs:
"Emperor Pilaf Saga", "Tournament Saga", "Red Ribbon Army Saga", "Fortuneteller Baba Saga", "Tien Shinhan Saga", "King Piccolo Saga", "Piccolo Jr. Saga", "Raditz Saga", "Vegeta Saga", "Namek Saga", "Captain Ginyu Saga", "Frieza Saga", "Trunks Saga", "Androids Saga", "Imperfect Cell Saga", "Perfect Cell Saga", "Cell Games Saga", "Great Saiyaman Saga", "World Tournament Saga", "Babidi Saga", "Majin Buu Saga", "Fusion Saga", "Kid Buu Saga".

Rules:
- Extract EVERY valid canon statement in the text (do NOT stop after 1 item), covering early DB, Saiyan, Namek/Frieza, Trunks, Androids, Cell, and Buu sagas.
- Use outcome_type="stated_superior" (or "draw" for equal power like "Piccolo equal to Android 17") and is_1v1_fair=True.
- Put the exact form used in the statement for winner_form / loser_form ("Base", "Great Ape", "Kaioken", "Kaioken x4", "Super Saiyan", "Super Saiyan Second Grade", "Super Saiyan Third Grade", "Super Saiyan 2", "Super Saiyan 3", "Ultimate", "Neo Tri-Beam", "Fused with Kami", "Imperfect", "Semi-Perfect", "Perfect Form", "Super Perfect Form", "Innocent Buu", "Super Buu", "Kid Buu").
- Use English canonical names: Goku, Vegeta, Gohan, Piccolo, Future Trunks, Trunks, Goten, Gotenks, Vegito, Frieza, King Cold, Krillin, Tien, Yamcha, Master Roshi, King Piccolo, Kami, King Kai, King Yemma, Saibaman, Android 16, Android 17, Android 18, Android 19, Dr. Gero, Imperfect Cell, Semi-Perfect Cell, Perfect Cell, Dabura, Innocent Buu, Evil Buu, Super Buu, Kid Buu.
- NEVER split Ultimate Gohan into a separate character: use winner/loser="Gohan" and winner_form/loser_form="Ultimate".

Character: {character_name}
Wiki Power Text:
{power_text}"""
    return _call_gemini_batch(prompt, f"Character:{character_name}")
        
        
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


def main(refresh_all: bool = False) -> None:
    """Run AI battle extraction, validate records, save CSV, and load DuckDB."""
    load_dotenv()
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    _ = os.getenv("GEMINI_API_KEY")
    logs = load_raw_battle_logs(RAW_DATA_DIR / "raw_battle_logs.json")
    all_battles = []
    cache_dir = PROCESSED_DATA_DIR / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    for entry in logs:
        cache_path = cache_dir / f"{entry['saga'].replace(' ', '_')}.json"
        if refresh_all or not cache_path.exists():
            battles = extract_battles_with_llm(
                entry["plot_text"],
                saga_hint=entry["saga"],
                battles_hint=entry["battles_featured"],
            )
            cache_path.write_text(json.dumps(battles, indent=2), encoding="utf-8")
            time.sleep(1.5)
        else:
            battles = json.loads(cache_path.read_text(encoding="utf-8"))
        all_battles.extend(battles)
        print(f"{entry['saga']}: extracted {len(battles)} battles")

    char_power_path = RAW_DATA_DIR / "raw_character_power.json"
    if char_power_path.exists():
        char_logs = load_raw_battle_logs(char_power_path)
        for entry in char_logs:
            c_name = entry["character"]
            cache_path = cache_dir / f"char_{c_name.replace(' ', '_')}.json"
            if refresh_all or not cache_path.exists():
                comps = extract_character_comparisons_with_llm(c_name, entry["power_text"])
                cache_path.write_text(json.dumps(comps, indent=2), encoding="utf-8")
                time.sleep(1.5)
            else:
                comps = json.loads(cache_path.read_text(encoding="utf-8"))
            all_battles.extend(comps)
            print(f"Character {c_name}: extracted {len(comps)} comparisons")
    battles_csv = PROCESSED_DATA_DIR / "battles_extracted.csv"
    df_battles = pd.DataFrame(all_battles)
    df_battles.to_csv(battles_csv, index=False)
    load_to_duckdb(RAW_DATA_DIR / "raw_power_levels.csv", battles_csv)
    print("Total battles:", len(df_battles))
    print(df_battles.head())
    print(f"AI extraction pipeline ready. Processed output dir: {PROCESSED_DATA_DIR}")


if __name__ == "__main__":
    import sys
    main(refresh_all=("--refresh" in sys.argv))
