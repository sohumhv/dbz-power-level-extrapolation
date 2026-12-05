"""Milestone 1: Scrape canonical Dragon Ball / DBZ power level tables and raw battle logs.

Pipeline role:
    Bronze/Raw ingestion layer. Pulls HTML tables of canonical power levels
    (Dragon Ball through Frieza Saga) and narrative battle summaries into
    ``data/raw/`` without mutating the source data.

Usage:
    python -m src.ingestion.scrape_wiki
"""

from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

# Polite HTTP headers so wiki servers identify the client cleanly
DEFAULT_HEADERS = {
    "User-Agent": "dbz-power-level-extrapolation/0.1 (educational-data-project)"
}

# Candidate Dragon Ball Wiki sources (verify exact table structure in browser/notebook)
POWER_LEVELS_URL = "https://dragonball.fandom.com/wiki/List_of_Power_Levels"
BATTLES_URL = "https://dragonball.fandom.com/wiki/List_of_battles"


def fetch_html(url: str, timeout: int = 15) -> str:
    """Fetch raw HTML content from a target URL.

    TODO (Step 1):
        1. Call ``requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)``.
        2. Raise an error on non-2xx responses with ``response.raise_for_status()``.
        3. Return ``response.text``.
    """
    raise NotImplementedError("TODO: Implement fetch_html() using requests.get")


def parse_power_level_tables(html: str) -> pd.DataFrame:
    """Extract canonical power level HTML tables into a raw DataFrame.

    TODO (Step 2):
        1. Parse ``html`` with ``BeautifulSoup(html, "lxml")`` to inspect section headings
           (e.g., ``h2`` / ``h3`` tags for Saga names) alongside ``table.wikitable`` elements.
        2. Hint: ``pd.read_html(StringIO(str(table)))`` can parse individual HTML tables
           quickly, while BeautifulSoup lets you attach the nearest preceding saga heading
           as a ``saga`` column.
        3. Keep raw columns intact (character, power_level_raw, saga, source_note) so
           cleaning/typing happens downstream in dbt staging models.
    """
    raise NotImplementedError("TODO: Implement parse_power_level_tables()")


def parse_battle_logs(html: str) -> list[dict[str, str]]:
    """Extract raw unstructured battle descriptions for Milestone 2 AI parsing.

    TODO (Step 3):
        1. Parse ``html`` with ``BeautifulSoup(html, "lxml")``.
        2. Target list items or table rows containing battle summaries (saga, title,
           raw_narrative_text).
        3. Return a list of dicts ready to be saved as JSONL or CSV in ``data/raw/``.
    """
    raise NotImplementedError("TODO: Implement parse_battle_logs()")


def main() -> None:
    """Run the Milestone 1 scraping workflow and persist raw outputs to data/raw/."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    # TODO (Step 4):
    # 1. Fetch POWER_LEVELS_URL, save raw HTML snapshot (e.g., data/raw/power_levels.html)
    #    so you can iterate offline without hammering the wiki!
    # 2. Call parse_power_level_tables(html) and save to data/raw/raw_power_levels.csv.
    # 3. Fetch BATTLES_URL, save raw HTML snapshot, call parse_battle_logs(html),
    #    and save to data/raw/raw_battle_logs.json (or .csv).
    print(f"Ready to scrape raw data into: {RAW_DATA_DIR}")


if __name__ == "__main__":
    main()
