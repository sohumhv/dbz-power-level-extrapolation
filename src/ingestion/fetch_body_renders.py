"""Fetch high-resolution transparent full-body official artwork per saga & form into app/assets/bodies/."""
from __future__ import annotations

import json
import pathlib
import time
import urllib.parse
import urllib.request
from collections import deque

from PIL import Image

OUT_DIR = pathlib.Path("app/assets/bodies")
API_URL = "https://dragonball.fandom.com/api.php"
HEADERS = {"User-Agent": "goku-data-analytics/1.0 (educational project)"}

# Official transparent/clean full-body renders per fighter, saga, and form (Sparking Zero / Legends / Dokkan / Manga)
BODY_QUERIES: dict[str, list[str]] = {
    # Goku progression
    "goku_kid": ["Kid Goku Sparking Zero", "Goku Kid Dokkan", "Son Goku Dragon Ball artwork.png"],
    "goku": ["File:Sparking! Zero - Goku (Z-Early) artwork.png"],  # base form (black hair); generic queries returned SSJ art
    "goku_ssj": ["File:Sparking! Zero - SSJ Goku (Z-Mid) artwork.png", "Super Saiyan Goku Mid artwork.png"],
    "goku_ssj2": ["Goku SSJ2 Sparking Zero", "Super Saiyan 2 Goku End Sparking Zero", "SSJ2 Goku Dokkan.png"],
    "goku_ssj3": ["Goku SSJ3 Sparking Zero", "Super Saiyan 3 Goku Sparking Zero", "SSJ3 Goku Dokkan.png"],
    # Gohan progression
    "gohan_kid": ["Kid Gohan Sparking Zero", "Gohan Kid Saiyan Saga.png", "Gohan Namek artwork.png"],
    "gohan_ssj": ["Teen Gohan SSJ Sparking Zero", "Gohan Teen Super Saiyan Sparking Zero"],
    "gohan_ssj2": ["Teen Gohan SSJ2 Sparking Zero", "Super Saiyan 2 Gohan Youth Dokkan", "SSJ2 Teen Gohan artwork.png"],
    "gohan_saiyaman": ["File:Sparking! Zero - Great Saiyaman artwork.png"],  # Great Saiyaman Saga only
    "gohan_adult": ["File:Sparking! Zero - Gohan (Adult) artwork.png"],  # World Tournament -> Majin Buu
    "gohan_teen": ["File:Sparking! Zero - Gohan (Teen) artwork.png"],  # Androids -> Cell Games, Base
    # yamcha_db: cut out (macOS Vision) from "File:DB Legends - Wasteland Bandit Yamcha (DBL31-03S) Interactive Character Illustration.png"
    "gohan_adult_ssj": ["File:Sparking! Zero - SSJ Gohan (Adult) artwork.png"],
    "gohan_adult_ssj2": ["File:Sparking! Zero - SSJ2 Gohan (Adult) artwork.png"],
    "gohan_ultimate": ["Ultimate Gohan Sparking Zero", "Ultimate Gohan Dokkan", "Mystic Gohan artwork.png"],
    # Vegeta progression
    "vegeta_saiyan": ["Vegeta Scouter Sparking Zero", "Vegeta Saiyan Saga artwork.png"],
    "vegeta_ssj": ["File:Sparking! Zero - Super Vegeta artwork.png", "Super Saiyan Vegeta Sparking Zero"],
    "vegeta_majin": ["Majin Vegeta Sparking Zero", "Majin Vegeta Dokkan"],
    "vegeta": ["Vegeta Z End Sparking Zero", "Vegeta Cell Saga artwork.png"],
    # Piccolo & Earthlings & Hybrids
    "piccolo": ["Piccolo Sparking Zero", "Piccolo Z Early Sparking Zero", "Piccolo Daizenshuu.png"],
    "future_trunks": ["File:Sparking! Zero - SSJ Future Trunks artwork.png", "File:Sparking! Zero - Future Trunks artwork.png"],
    "future_trunks_armor": ["File:Sparking! Zero - Super Trunks artwork.png", "File:Sparking! Zero - SSJ Future Trunks artwork.png"],
    "trunks": ["Kid Trunks Sparking Zero", "Trunks Kid Super Saiyan Dokkan", "Trunks Kid artwork.png"],
    "goten": ["Goten Sparking Zero", "Goten Kid artwork.png"],
    "goten_ssj": ["File:Sparking! Zero - SSJ Goten artwork.png", "Goten Super Saiyan artwork"],
    "gotenks": ["File:Sparking! Zero - Gotenks artwork.png"],  # base form; generic query returned SSJ3
    "gotenks_ssj": ["File:Sparking! Zero - Super Gotenks artwork.png"],
    "gotenks_ssj3": ["Gotenks SSJ3 Sparking Zero", "Super Saiyan 3 Gotenks Dokkan"],
    "vegito": ["File:Sparking! Zero - Vegito artwork.png", "Vegito Sparking Zero"],
    "vegito_ssj": ["Super Vegito Sparking Zero", "Super Vegito Dokkan"],
    "krillin": ["Krillin Sparking Zero", "Krillin Saiyan Saga artwork.png"],
    "tien": ["Tien Sparking Zero", "Tien Shinhan Cell Saga artwork.png"],
    "yamcha": ["Yamcha Sparking Zero", "Yamcha Saiyan Saga artwork.png"],
    "chiaotzu": ["Chiaotzu Sparking Zero"],
    "master_roshi": ["Master Roshi Sparking Zero", "Muten Roshi artwork.png"],
    "mr_satan": ["Mr. Satan Sparking Zero", "Hercule Sparking Zero"],
    "videl": ["Videl Sparking Zero"],
    # Saiyans / Ginyu / Frieza / Androids / Cell / Buu villains
    "raditz": ["Raditz Sparking Zero"],
    "nappa": ["Nappa Sparking Zero"],
    "saibaman": ["Saibaman Sparking Zero"],
    "cui": ["File:Sparking! Zero - Cui artwork.png", "Cui artwork.png"],
    "dodoria": ["Dodoria Sparking Zero"],
    "zarbon": ["Zarbon Sparking Zero"],
    "zarbon_monster": ["File:Sparking! Zero - Monster Zarbon artwork.png", "Zarbon Monster Form artwork.png"],
    "guldo": ["Guldo Sparking Zero"],
    "recoome": ["Recoome Sparking Zero"],
    "burter": ["File:Sparking! Zero - Burter artwork.png", "Burter Sparking Zero"],
    "jeice": ["Jeice Sparking Zero"],
    "captain_ginyu": ["Captain Ginyu Sparking Zero"],
    "frieza_first": ["Frieza 1st Form Sparking Zero", "First Form Frieza artwork.png"],
    "frieza_second": ["Frieza 2nd Form Sparking Zero", "Second Form Frieza artwork.png"],
    "frieza_third": ["Frieza 3rd Form Sparking Zero", "Third Form Frieza artwork.png"],
    "frieza_final": ["File:Sparking! Zero - 4th Form Frieza (Z) artwork.png", "Frieza Final Form artwork.png"],
    "frieza_full_power": ["File:Sparking! Zero - 100% Full Power Frieza (Z) artwork.png"],
    "frieza_mecha": ["Mecha Frieza Sparking Zero", "Mecha Frieza artwork.png"],
    "king_cold": ["King Cold Sparking Zero", "King Cold artwork.png"],
    "android_19": ["Android 19 Sparking Zero"],
    "dr_gero": ["Dr. Gero Sparking Zero"],
    "android_18": ["Android 18 Sparking Zero", "Android 18 Android Saga artwork.png"],
    "android_17": ["Android 17 Z Sparking Zero", "Android 17 Sparking Zero"],
    "android_16": ["Android 16 Sparking Zero"],
    "imperfect_cell": ["File:Sparking! Zero - Imperfect Cell artwork.png", "Imperfect Cell artwork.png"],
    "semi_perfect_cell": ["File:Sparking! Zero - Semi-Perfect Cell artwork.png", "Semi-Perfect Cell artwork.png"],
    "perfect_cell": ["File:Sparking! Zero - Perfect Cell artwork.png", "Perfect Cell artwork.png"],
    "super_perfect_cell": ["File:Sparking! Zero - Super Perfect Cell artwork.png", "FighterZ - Super Perfect Cell artwork.png"],
    "cell_jr": ["Cell Jr. Sparking Zero"],
    "dabura": ["Dabura Sparking Zero"],
    "shin": ["Supreme Kai artwork.png", "Shin Dragon Ball Z artwork.png"],
    "innocent_buu": ["Majin Buu Good Sparking Zero", "Majin Buu Fat artwork.png"],
    "evil_buu": ["Majin Buu Evil Sparking Zero", "Evil Buu artwork.png"],
    "super_buu": ["Super Buu Sparking Zero"],
    "buutenks": ["Super Buu Gotenks Absorbed Sparking Zero", "Super Buu (Gotenks absorbed).png"],
    "buuhan": ["Super Buu Gohan Absorbed Sparking Zero", "Super Buu (Gohan absorbed) artwork"],
    "kid_buu": ["Kid Buu Sparking Zero"],
    # Original DB Icons / Bodies
    "king_piccolo": ["File:Dokkan Battle - Terror Strikes Again Demon King Piccolo (Elder).png", "King Piccolo Dokkan"],
    "tambourine": ["Tambourine artwork.png", "Tambourine Dragon Ball"],
    "drum": ["File:Dokkan Battle Terror's Descent Drum card (Demon Clansman Drum R-SR).jpg"],
    "cymbal": ["File:Cymbal anim.PNG", "Cymbal Dragon Ball artwork"],
    "grandpa_gohan": ["Grandpa Gohan artwork.png", "Grandpa Gohan Dokkan"],
    "mercenary_tao": ["File:Mercenarytao1.PNG", "Mercenary Tao artwork.png", "Tao Pai Pai Dokkan"],
    "kami": ["Kami artwork.png", "Kami Dragon Ball Z"],
    "mr_popo": ["Mr. Popo artwork.png"],
    "korin": ["File:Super Hero - Korin artwork.png", "Korin artwork.png"],
    "yajirobe": ["Yajirobe Sparking Zero", "Yajirobe artwork.png"],
    "nail": ["File:Sparking! Zero - Nail artwork.png"],
    "oolong": ["File:Daima - Oolong design.png"],
    "ox_king": ["File:Daima - Ox-King design.png"],
    "puar": ["File:Daima - Puar design.png"],
    # NOTE: early-DB bodies with no clean wiki render (Bacterian, Giran, Ranfan, Man-Wolf, Korin,
    # Tambourine, Red Ribbon officers, Bandages, Farmer, etc.) were cut out of their anime portraits
    # in app/assets/characters/ with macOS Vision subject lifting; this script does not regenerate them.
}


def _api_get(params: dict[str, str]) -> dict:
    qs = urllib.parse.urlencode({**params, "format": "json"})
    req = urllib.request.Request(f"{API_URL}?{qs}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _search_best_transparent_png(query: str) -> str | None:
    if query.startswith("File:"):
        hits = [{"title": query}]
    else:
        data = _api_get({
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srnamespace": "6",
            "srlimit": "8",
        })
        hits = data.get("query", {}).get("search", [])
    if not hits:
        return None
    # Strongly prefer Sparking Zero / Dokkan / transparent PNG full renders over icons/episode stills
    def rank_key(h: dict) -> tuple[int, int, int, int]:
        t = h["title"].lower()
        is_png = 1 if t.endswith(".png") else 0
        is_official_render = 1 if any(k in t for k in ("sparking", "dokkan", "legend", "budokai", "fighterz", "kakarot")) else 0
        not_ep = 0 if any(k in t for k in ("ep.", "episode", "chapter", "ch.", "gif", "icon", "card", "banner", "trailer")) else 1
        return (is_png, is_official_render, not_ep, 1 if "artwork" in t or "render" in t else 0)

    for hit in sorted(hits, key=rank_key, reverse=True)[:4]:
        info = _api_get({
            "action": "query",
            "titles": hit["title"],
            "prop": "imageinfo",
            "iiprop": "url|size",
            "iiurlwidth": "520",
        })
        for page in info.get("query", {}).get("pages", {}).values():
            iis = page.get("imageinfo", [])
            if not iis:
                continue
            ii = iis[0]
            if ii.get("width", 0) < 120 or ii.get("height", 0) < 120:
                continue
            url = ii.get("thumburl") or ii.get("url")
            if url:
                return url
    return None


def _ensure_transparent_cutout(dest: pathlib.Path) -> None:
    """Trim transparent margin cleanly; if opaque uniform backdrop exists on corners, flood-fill to alpha=0."""
    im = Image.open(dest).convert("RGBA")
    w, h = im.size
    px = im.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    if all(c[3] > 240 for c in corners):
        # Flood-fill uniform outer background color connected to edges
        bg = corners[0][:3]
        tol = 28
        visited = set()
        q: deque[tuple[int, int]] = deque()
        for sx, sy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
            c = px[sx, sy][:3]
            if sum(abs(a - b) for a, b in zip(c, bg)) <= tol * 3:
                q.append((sx, sy))
                visited.add((sx, sy))
        while q:
            x, y = q.popleft()
            r, g, b, _ = px[x, y]
            px[x, y] = (r, g, b, 0)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                    nr, ng, nb, na = px[nx, ny]
                    if na > 0 and sum(abs(a - b) for a, b in zip((nr, ng, nb), bg)) <= tol * 3:
                        visited.add((nx, ny))
                        q.append((nx, ny))
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    im.save(dest, format="PNG")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok, failed = [], []
    for stem, queries in BODY_QUERIES.items():
        dest = OUT_DIR / f"{stem}.png"
        if dest.exists() and dest.stat().st_size > 2000:
            continue
        url = None
        for q in queries:
            try:
                url = _search_best_transparent_png(q)
            except Exception:
                url = None
            if url:
                break
        if url:
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                data = urllib.request.urlopen(req, timeout=20).read()
                if len(data) > 1500:
                    dest.write_bytes(data)
                    _ensure_transparent_cutout(dest)
                    ok.append(stem)
                    time.sleep(0.08)
                    continue
            except Exception:
                pass
        failed.append(stem)
    print(f"Downloaded/processed {len(ok)} body renders. Failed ({len(failed)}): {failed}")


if __name__ == "__main__":
    main()
