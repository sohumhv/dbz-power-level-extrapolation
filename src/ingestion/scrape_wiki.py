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
import json
import time
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

# Polite HTTP headers so wiki servers identify the client cleanly
DEFAULT_HEADERS = {
    "User-Agent": "dbz-power-level-extrapolation/0.1 (educational-data-project)"
}

# Candidate Dragon Ball Wiki sources (verify exact table structure in browser/notebook)
POWER_LEVELS_URL = "https://www.kanzenshuu.com/battle-power/list/"
FANDOM_API_URL = "https://dragonball.fandom.com/api.php"
CANON_SAGA_PAGES = [
    # Original Dragon Ball
    "Emperor_Pilaf_Saga",
    "Tournament_Saga",
    "Red_Ribbon_Army_Saga",
    "Fortuneteller_Baba_Saga",
    "Tien_Shinhan_Saga",
    "King_Piccolo_Saga",
    "Piccolo_Jr._Saga",
    # Dragon Ball Z (Pre-Android Training)
    "Raditz_Saga",
    "Vegeta_Saga",
    "Namek_Saga",
    "Captain_Ginyu_Saga",
    "Frieza_Saga",
    # Dragon Ball Z (Post-Frieza through End of Z)
    "Trunks_Saga",
    "Androids_Saga",
    "Imperfect_Cell_Saga",
    "Perfect_Cell_Saga",
    "Cell_Games_Saga",
    "Great_Saiyaman_Saga",
    "World_Tournament_Saga",
    "Babidi_Saga",
    "Majin_Buu_Saga",
    "Fusion_Saga",
    "Kid_Buu_Saga",
]

def fetch_html(url: str, timeout: int = 15) -> str:
    """Fetch raw HTML content from a target URL."""
    
    response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.text

def fetch_fandom_page_html(page_title: str, timeout: int = 15) -> str:
    response = requests.get(FANDOM_API_URL, params={"action": "parse", "page": page_title, "prop": "text", "format": "json"}, headers=DEFAULT_HEADERS, timeout=timeout) 
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise ValueError(f"Fandom API error for {page_title}: {data['error']}")
    return data["parse"]["text"]["*"]
def parse_power_level_tables(html: str) -> pd.DataFrame:
    """Extract canonical power level HTML tables into a raw DataFrame."""
    soup = BeautifulSoup(html, "lxml")
    current_section = "Unknown"
    rows = []
    for tag in soup.find_all(["h2", "h3", "h4", "div"]):
        if tag.name in ("h2", "h3", "h4"):
            current_section = tag.get_text(" ", strip=True)
        elif tag.name == "div" and "bp-list" in (tag.get("class") or []):
            current_character = None
            for li in tag.find_all("li"):
                span = li.find("span")
                strong = li.find("strong")
                if span is not None:
                    source_note = span.get_text(" ", strip=True)
                    span.extract()
                else:
                    source_note = ""
                is_sub = "sub" in (li.get("class") or [])
                if not is_sub:
                    strong_text = strong.get_text(" ", strip=True).rstrip(":")
                    current_character = strong_text
                    strong.extract()
                    form_raw = "Base"
                    power_level_raw = li.get_text(" ", strip=True)
                else:
                    strong.extract()
                    remaining = li.get_text(" ", strip=True)
                    if ":" in remaining:
                        form_raw, power_level_raw = remaining.rsplit(":", maxsplit =1)
                    else:
                        form_raw = "Unknown"
                        power_level_raw = remaining
                rows.append({"section": current_section, "character_raw": current_character, "form_raw": form_raw, "power_level_raw": power_level_raw, "source_note": source_note})                               
            
    return pd.DataFrame(rows)


def parse_battle_logs(html: str, saga_name: str = "Unknown") -> dict:
    """Extract raw unstructured battle descriptions for Milestone 2 AI parsing."""
    soup = BeautifulSoup(html, "lxml")
    bf = soup.find(id="Battles_Featured")
    battles_featured = []
    if bf is not None:
        bf_heading = bf.find_parent(["h2", "h3"])
        battle_list = bf_heading.find_next_sibling(["ul", "ol"])
        if battle_list is not None:
            battles_featured = [li.get_text(" ", strip=True) for li in battle_list.find_all("li")]
    paragraphs = []
    pl = soup.find(id="Plot")
    if pl is not None:
        pl_heading = pl.find_parent(["h2", "h3"])
        for sib in pl_heading.find_next_siblings():
            if sib.name == "h2": break
            if sib.name == "p": paragraphs.append(sib.get_text(" ", strip=True))
    plot_text = "\n\n".join(paragraphs)
    return {"saga": saga_name, "battles_featured": battles_featured, "plot_text": plot_text}


def main() -> None:
    """Run the Milestone 1 scraping workflow and persist raw outputs to data/raw/."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = RAW_DATA_DIR / "power_levels.html"
    if not html_path.exists():
        html = fetch_html(POWER_LEVELS_URL)
        html_path.write_text(html, encoding="utf-8")
    else:
        html = html_path.read_text(encoding="utf-8")
    print(f"Loaded {len(html)} characters from {html_path}")
    print(f"Ready to scrape raw data into: {RAW_DATA_DIR}")
    df_power = parse_power_level_tables(html)
    df_power.to_csv(RAW_DATA_DIR / "raw_power_levels.csv", index=False)
    print("Rows parsed:", len(df_power))
    print(df_power.head())
    sagas_dir = RAW_DATA_DIR / "sagas"
    sagas_dir.mkdir(parents=True, exist_ok=True)
    battle_logs = []
    for page_title in CANON_SAGA_PAGES:
        saga_path = sagas_dir / f"{page_title}.html"
        if not saga_path.exists():
            saga_html = fetch_fandom_page_html(page_title)
            saga_path.write_text(saga_html, encoding="utf-8")
            print(f"Saved {page_title}")
            time.sleep(0.3)
        else:
            saga_html = saga_path.read_text(encoding="utf-8")
        record = parse_battle_logs(saga_html, saga_name=page_title.replace("_", " "))
        battle_logs.append(record)
    battles_path = RAW_DATA_DIR / "raw_battle_logs.json"
    battles_path.write_text(json.dumps(battle_logs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved{len(battle_logs)} sagas to {battles_path}")
if __name__ == "__main__":
    main()

