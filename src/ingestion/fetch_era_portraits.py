"""Fetch all missing minor/early DB character portraits and era/form-specific variants from Dragon Ball Wiki."""
from __future__ import annotations

import json
import pathlib
import re
import time
import urllib.parse
import urllib.request

OUT_DIR = pathlib.Path("app/assets/characters")
API_URL = "https://dragonball.fandom.com/api.php"
HEADERS = {"User-Agent": "goku-data-analytics/1.0 (educational project)"}

# Exact output stem -> candidate Dragon Ball Wiki page titles or image file search terms
TARGETS: dict[str, list[str]] = {
    # Missing DB / DBZ named characters
    "bacterian": ["Bacterian"],
    "bandages_the_mummy": ["Bandages the Mummy"],
    "bubbles": ["Bubbles"],
    "captain_violet": ["Colonel Violet", "Captain Violet"],
    "chi_chi": ["Chi-Chi"],
    "colonel_silver": ["Colonel Silver"],
    "commander_red": ["Commander Red"],
    "cymbal": ["Cymbal"],
    "drum": ["Drum"],
    "fangs_the_vampire": ["Fangs the Vampire"],
    "farmer": ["Farmer"],
    "future_gohan": ["Future Gohan"],
    "general_blue": ["General Blue"],
    "general_white": ["General White"],
    "giran": ["Giran"],
    "gregory": ["Gregory"],
    "king_chappa": ["King Chappa"],
    "launch": ["Launch"],
    "mai": ["Mai"],
    "man_wolf": ["Man-Wolf"],
    "master_shen": ["Master Shen"],
    "moori": ["Moori"],
    "mr_popo": ["Mr. Popo"],
    "nam": ["Nam"],
    "oolong": ["Oolong"],
    "ox_king": ["Ox-King"],
    "pilaf": ["Emperor Pilaf", "Pilaf"],
    "princess_snake": ["Princess Snake"],
    "puar": ["Puar"],
    "ranfan": ["Ranfan"],
    "see_through_the_invisible_man": ["See-Through the Invisible Man"],
    "semi_perfect_cell": ["Cell#Semi-Perfect Form", "Semi-Perfect Cell", "Cell"],
    "sergeant_metallic": ["Major Metallitron", "Sergeant Metallic"],
    "shu": ["Shu"],
    "staff_officer_black": ["Staff Officer Black"],
    "tambourine": ["Tambourine"],
    "yajirobe": ["Yajirobe"],
    "evil_buu": ["Evil Buu", "Super Buu#Evil Buu"],
    "super_buu": ["Super Buu"],
    "kid_buu": ["Kid Buu"],
    "innocent_buu": ["Innocent Buu"],
    # Era & Form variants (downloaded via targeted wiki file search + pageimages fallback)
}

# Exact Wiki File: search queries for era/form-specific portraits so Frieza shows Final Form / Mecha,
# Goku shows Kid / DBZ / SSJ / SSJ3, Gohan shows Kid / SSJ2 / Ultimate, Vegeta shows Scouter / SSJ / Majin, etc.
WIKI_FILE_SEARCH: dict[str, list[str]] = {
    "frieza_first": ["Frieza First Form artwork", "Freeza 1st form", "Frieza first form"],
    "frieza_second": ["Frieza Second Form", "Freeza 2nd form"],
    "frieza_final": ["Frieza Final Form", "Frieza 100% Full Power", "True Form Frieza"],
    "frieza_mecha": ["Mecha Frieza", "Mecha Freeza"],
    "goku_kid": ["Kid Goku Dragon Ball", "Goku childhood", "Son Goku kid"],
    "goku_ssj": ["Super Saiyan Goku", "Goku Super Saiyan Namek", "Goku SSJ"],
    "goku_ssj2": ["Super Saiyan 2 Goku", "Goku SSJ2"],
    "goku_ssj3": ["Super Saiyan 3 Goku", "Goku SSJ3"],
    "gohan_kid": ["Kid Gohan Saiyan Saga", "Kid Gohan Namek", "Gohan childhood"],
    "gohan_ssj": ["Gohan Super Saiyan Cell Games", "Teen Gohan Super Saiyan"],
    "gohan_ssj2": ["Super Saiyan 2 Teen Gohan", "Gohan SSJ2 Cell Games"],
    "gohan_saiyaman": ["Gohan High School", "Great Saiyaman Gohan"],
    "gohan_ultimate": ["Ultimate Gohan", "Mystic Gohan"],
    "vegeta_saiyan": ["Vegeta Saiyan Saga", "Vegeta Scouter"],
    "vegeta_ssj": ["Super Saiyan Vegeta", "Super Vegeta"],
    "vegeta_majin": ["Majin Vegeta"],
    "future_trunks_armor": ["Future Trunks Saiyan Armor", "Super Trunks"],
    "gotenks_ssj": ["Super Saiyan Gotenks"],
    "gotenks_ssj3": ["Super Saiyan 3 Gotenks", "Gotenks SSJ3"],
    "vegito_ssj": ["Super Vegito", "Vegito Super Saiyan"],
    "semi_perfect_cell": ["Semi-Perfect Cell"],
    "perfect_cell": ["Perfect Cell"],
    "imperfect_cell": ["Imperfect Cell"],
    "zarbon_monster": ["Zarbon Monster Form", "Zarbon transformed"],
}


def _api_get(params: dict[str, str]) -> dict:
    qs = urllib.parse.urlencode({**params, "format": "json"})
    req = urllib.request.Request(f"{API_URL}?{qs}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download(url: str, dest: pathlib.Path) -> bool:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    if len(data) < 500:
        return False
    dest.write_bytes(data)
    return True


def _fetch_pageimage(title: str) -> str | None:
    clean_title = title.split("#")[0]
    data = _api_get({
        "action": "query",
        "titles": clean_title,
        "prop": "pageimages",
        "piprop": "thumbnail",
        "pithumbsize": "320",
        "redirects": "1",
    })
    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        thumb = page.get("thumbnail", {}).get("source")
        if thumb:
            return thumb
    return None


def _search_wiki_file_thumb(query: str) -> str | None:
    data = _api_get({
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srnamespace": "6",  # File namespace
        "srlimit": "8",
    })
    hits = data.get("query", {}).get("search", [])
    if not hits:
        return None
    # Prefer artwork/manga/anime PNGs over tiny icons or episode cards
    preferred = sorted(
        hits,
        key=lambda h: (
            0 if any(k in h["title"].lower() for k in ("dokkan", "legend", "ep", "episode", "ch", "chapter", "gif")) else 1,
            1 if h["title"].lower().endswith(".png") else 0,
        ),
        reverse=True,
    )
    for hit in preferred[:4]:
        info = _api_get({
            "action": "query",
            "titles": hit["title"],
            "prop": "imageinfo",
            "iiprop": "url|size",
            "iiurlwidth": "320",
        })
        for page in info.get("query", {}).get("pages", {}).values():
            iis = page.get("imageinfo", [])
            if not iis:
                continue
            ii = iis[0]
            w = ii.get("width", 0)
            h = ii.get("height", 0)
            if w < 100 or h < 100:
                continue
            url = ii.get("thumburl") or ii.get("url")
            if url:
                return url
    return None


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok, failed = [], []

    for stem, titles in TARGETS.items():
        dest = OUT_DIR / f"{stem}.png"
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        url = None
        for t in titles:
            try:
                url = _fetch_pageimage(t)
                if not url:
                    url = _search_wiki_file_thumb(t)
            except Exception:
                url = None
            if url:
                break
        if url and _download(url, dest):
            ok.append(stem)
        else:
            failed.append(stem)
        time.sleep(0.1)

    for stem, queries in WIKI_FILE_SEARCH.items():
        dest = OUT_DIR / f"{stem}.png"
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        url = None
        for q in queries:
            try:
                url = _search_wiki_file_thumb(q)
            except Exception:
                url = None
            if url:
                break
        if url and _download(url, dest):
            ok.append(stem)
        else:
            failed.append(stem)
        time.sleep(0.1)

    print(f"Downloaded {len(ok)} new portraits: {ok}")
    print(f"Failed ({len(failed)}): {failed}")


if __name__ == "__main__":
    main()
