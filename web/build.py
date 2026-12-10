"""Build the static (never-sleeping) site from the same gold data the Streamlit app reads.

    python web/build.py            # writes web/dist/
GitHub Actions runs this on every push to main (.github/workflows/pages.yml).
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import duckdb
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.arcs import ARC_GROUPS, SAGA_TO_ARC  # noqa: E402
from src.battle_record import battle_record  # noqa: E402
from src.portraits import portrait_for_row  # noqa: E402

WEB = ROOT / "web"
DIST = WEB / "dist"
THUMB_HEIGHT = 240


def main() -> None:
    preds = pd.read_csv(ROOT / "data" / "gold" / "extrapolated_power_levels.csv").sort_values("saga_index")
    forms = pd.read_csv(ROOT / "data" / "gold" / "extrapolated_form_power_levels.csv")
    battles = duckdb.connect(str(ROOT / "data" / "dbz.duckdb"), read_only=True).execute("select * from stg_battles").df()

    # Same precedence as the app: bodies/ overrides characters/
    portraits: dict[str, str] = {}
    for folder in ("characters", "bodies"):
        for path in (ROOT / "app" / "assets" / folder).glob("*.png"):
            portraits[path.stem] = str(path)

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "img").mkdir(parents=True)

    peak = forms[forms["is_peak_form"]].drop_duplicates(["character_name", "saga_index"])
    peak = {(r.character_name, int(r.saga_index)): (float(r.power_level), r.form_name) for r in peak.itertuples()}

    used: set[str] = set()
    sagas: dict[str, list[dict]] = {}
    for r in preds.itertuples():
        key = (r.character_name, int(r.saga_index))
        log10 = r.log10_power if pd.notna(r.log10_power) else r.log10_power_pred
        power, form = peak.get(key, (float(10 ** log10), str(r.peak_form_label)))
        source = portrait_for_row(r.character_name, int(r.saga_index), form, portraits)
        image = None
        if source:
            image = f"img/{Path(source).stem}.webp"
            if source not in used:
                used.add(source)
                with Image.open(source) as im:
                    im = im.convert("RGBA")
                    if im.height > THUMB_HEIGHT:
                        im = im.resize((round(im.width * THUMB_HEIGHT / im.height), THUMB_HEIGHT), Image.LANCZOS)
                    im.save(DIST / image, "WEBP", quality=82)
        sagas.setdefault(r.saga, []).append(
            {"n": r.character_name, "p": power, "f": form, "obs": bool(r.is_manga_observed), "img": image}
        )
    for rows in sagas.values():
        rows.sort(key=lambda row: -row["p"])

    record = battle_record(preds, battles)
    for miss in record["misses"]:
        miss["arc"] = SAGA_TO_ARC.get(miss["saga"], "")

    data = {
        "arcs": [{"name": a, "series": s, "sagas": [x for x in g if x in sagas]} for a, s, g in ARC_GROUPS],
        "sagas": sagas,
        "record": record,
        "stats": {"fighters": int(preds["character_name"].nunique()), "sagas": len(sagas)},
    }
    (DIST / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    for name in ("index.html", "style.css", "app.js"):
        shutil.copy(WEB / name, DIST / name)
    size = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print(f"Built {DIST}: {len(used)} portraits, {len(sagas)} sagas, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
