"""Fetch canonical character portraits from the Dragon Ball Wiki API and save compact PNG thumbnails.

Usage:
    python -m src.ingestion.fetch_portraits
"""

from io import BytesIO
from pathlib import Path

from PIL import Image
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = PROJECT_ROOT / "app" / "assets" / "characters"
FANDOM_API_URL = "https://dragonball.fandom.com/api.php"
HEADERS = {"User-Agent": "dbz-power-level-extrapolation/0.1 (educational-data-project)"}

# Map canonical dashboard fighter names -> exact Dragon Ball Wiki page titles
WIKI_TITLE_MAP = {
    "Goku": "Goku",
    "Vegeta": "Vegeta",
    "Gohan": "Gohan",
    "Piccolo": "Piccolo",
    "Future Trunks": "Future Trunks",
    "Trunks": "Trunks",
    "Goten": "Goten",
    "Gotenks": "Gotenks",
    "Vegito": "Vegito",
    "Krillin": "Krillin",
    "Tien": "Tien Shinhan",
    "Yamcha": "Yamcha",
    "Chiaotzu": "Chiaotzu",
    "Master Roshi": "Master Roshi",
    "King Piccolo": "King Piccolo",
    "Raditz": "Raditz",
    "Nappa": "Nappa",
    "Saibaman": "Saibaman",
    "Cui": "Cui",
    "Dodoria": "Dodoria",
    "Zarbon": "Zarbon",
    "Guldo": "Guldo",
    "Recoome": "Recoome",
    "Burter": "Burter",
    "Jeice": "Jeice",
    "Captain Ginyu": "Captain Ginyu",
    "Nail": "Nail",
    "Frieza": "Frieza",
    "King Cold": "King Cold",
    "Android 19": "Android 19",
    "Dr. Gero": "Dr. Gero",
    "Android 18": "Android 18",
    "Android 17": "Android 17",
    "Android 16": "Android 16",
    "Imperfect Cell": "Cell",
    "Semi-Perfect Cell": "Cell",
    "Perfect Cell": "Cell",
    "Cell Jr.": "Cell Jr.",
    "Mr. Satan": "Mr. Satan",
    "Videl": "Videl",
    "Spopovich": "Spopovich",
    "Shin": "Shin",
    "Kibito": "Kibito",
    "Dabura": "Dabura",
    "Pui Pui": "Pui Pui",
    "Yakon": "Yakon",
    "Innocent Buu": "Innocent Buu",
    "Evil Buu": "Evil Buu",
    "Super Buu": "Super Buu",
    "Kid Buu": "Kid Buu",
    "Grandpa Gohan": "Grandpa Gohan",
    "Mercenary Tao": "Mercenary Tao",
    "Kami": "Kami",
    "Korin": "Korin",
    "King Kai": "King Kai",
    "King Yemma": "King Yemma",
}


def slugify_fighter(name: str) -> str:
    return (
        name.lower()
        .replace(".", "")
        .replace("'", "")
        .replace(" ", "_")
    )


def fetch_batch_thumbnails(titles: list[str]) -> dict[str, str]:
    """Query Fandom MediaWiki pageimages API for up to 50 titles at once."""
    url_map: dict[str, str] = {}
    for start in range(0, len(titles), 40):
        chunk = titles[start : start + 40]
        resp = requests.get(
            FANDOM_API_URL,
            params={
                "action": "query",
                "titles": "|".join(chunk),
                "prop": "pageimages",
                "pithumbsize": 240,
                "redirects": 1,
                "format": "json",
            },
            headers=HEADERS,
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json().get("query", {})
        norm = {n["from"]: n["to"] for n in data.get("normalized", [])}
        redir = {r["from"]: r["to"] for r in data.get("redirects", [])}
        pages_by_title = {
            p.get("title"): p.get("thumbnail", {}).get("source")
            for p in data.get("pages", {}).values()
            if p.get("thumbnail", {}).get("source")
        }
        for orig in chunk:
            t = norm.get(orig, orig)
            t = redir.get(t, t)
            if t in pages_by_title:
                url_map[orig] = pages_by_title[t]
    return url_map


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    needed = [
        (fighter, title)
        for fighter, title in WIKI_TITLE_MAP.items()
        if not (ASSETS_DIR / f"{slugify_fighter(fighter)}.png").exists()
    ]
    if not needed:
        print(f"All {len(WIKI_TITLE_MAP)} character portraits already cached in {ASSETS_DIR}")
        return

    unique_titles = sorted({title for _, title in needed})
    thumb_urls = fetch_batch_thumbnails(unique_titles)
    downloaded_cache: dict[str, Image.Image] = {}
    saved = 0
    for fighter, title in needed:
        url = thumb_urls.get(title)
        if not url:
            print(f"No thumbnail found for {fighter} ({title})")
            continue
        if title not in downloaded_cache:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            img = Image.open(BytesIO(r.content)).convert("RGBA")
            img.thumbnail((140, 140), Image.Resampling.LANCZOS)
            downloaded_cache[title] = img
        out_path = ASSETS_DIR / f"{slugify_fighter(fighter)}.png"
        downloaded_cache[title].save(out_path, format="PNG", optimize=True)
        saved += 1
    print(f"Saved {saved} character portraits into {ASSETS_DIR}")


if __name__ == "__main__":
    main()
