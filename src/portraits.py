"""Era- and form-accurate portrait choice, shared by the Streamlit app and the static site."""
from __future__ import annotations

import re


def fighter_slug(name: str) -> str:
    return name.lower().replace(".", "").replace("'", "").replace("-", "_").replace(" ", "_")


def portrait_for_row(fighter: str, saga_index: int, form_name: str, portraits: dict[str, str]) -> str | None:
    """Resolve the era- and form-accurate portrait data URI, falling back to base fighter slug."""
    f_low = str(form_name or "").lower()
    candidates: list[str] = []
    if fighter == "Frieza":
        if "mecha" in f_low or saga_index == 13:
            candidates.extend(["frieza_mecha", "frieza_final"])
        elif "100%" in f_low:
            candidates.extend(["frieza_full_power", "frieza_final"])
        elif "final" in f_low or (saga_index == 12 and "first" not in f_low and "second" not in f_low and "third" not in f_low):
            candidates.append("frieza_final")
        elif "third" in f_low:
            candidates.append("frieza_third")
        elif "second" in f_low:
            candidates.append("frieza_second")
        else:
            candidates.append("frieza_first")
    elif fighter == "Perfect Cell":
        if "super perfect" in f_low:
            candidates.extend(["super_perfect_cell", "perfect_cell"])
        else:
            candidates.append("perfect_cell")
    elif fighter == "Goku":
        if saga_index <= 6:
            candidates.append("goku_kid")
        elif saga_index == 7:
            candidates.extend(["goku_teen", "goku_kid", "goku"])
        elif "super saiyan 3" in f_low:
            candidates.extend(["goku_ssj3", "goku_ssj2", "goku_ssj"])
        elif "super saiyan 2" in f_low:
            candidates.extend(["goku_ssj2", "goku_ssj"])
        elif "super saiyan" in f_low:
            candidates.append("goku_ssj")
    elif fighter == "Krillin" and saga_index <= 7:
        candidates.extend(["krillin_kid", "krillin"])
    elif fighter == "Yamcha" and saga_index <= 4:
        candidates.extend(["yamcha_db", "yamcha"])  # long-haired desert bandit (Pilaf -> Baba)
    elif fighter == "Tien" and saga_index <= 7:
        candidates.extend(["tien_og", "tien"])
    elif fighter == "Chiaotzu" and saga_index <= 7:
        candidates.extend(["chiaotzu_og", "chiaotzu"])
    elif fighter == "Chi-Chi":
        if saga_index <= 4:
            candidates.extend(["chichi_kid", "chi_chi"])
        elif saga_index == 7:
            candidates.extend(["chichi_og", "chi_chi"])
    elif fighter == "Piccolo" and saga_index == 7:
        candidates.extend(["piccolo_og", "piccolo"])
    elif fighter == "King Piccolo":
        if "elder" in f_low or "old" in f_low:
            candidates.extend(["king_piccolo_elder", "king_piccolo"])
        elif "young" in f_low:
            candidates.extend(["king_piccolo_young", "king_piccolo"])
        else:
            candidates.extend(["king_piccolo", "king_piccolo_young", "king_piccolo_elder"])
    elif fighter == "Master Roshi" and ("jackie" in f_low or saga_index in (2, 5)):
        candidates.extend(["jackie_chun", "master_roshi"])
    elif fighter == "Gohan":
        if "ultimate" in f_low or saga_index >= 22:
            candidates.append("gohan_ultimate")
        elif saga_index == 17 and ("ssj2" in f_low or "super saiyan 2" in f_low or "father-son" in f_low):
            candidates.extend(["gohan_ssj2", "gohan_ssj"])
        elif 16 <= saga_index <= 17 and ("ssj" in f_low or "super saiyan" in f_low):
            candidates.append("gohan_ssj")
        elif 14 <= saga_index <= 17:
            candidates.append("gohan_teen")  # pre-teen Gohan (Androids -> Cell Games), never the adult render
        elif saga_index <= 13:
            candidates.append("gohan_kid")
        elif saga_index == 18:
            candidates.append("gohan_saiyaman")  # Great Saiyaman costume belongs to the Great Saiyaman Saga only
        elif 19 <= saga_index <= 21:
            # World Tournament / Babidi / Majin Buu: adult Gohan fights as himself (e.g. SSJ2 vs Dabura)
            if "super saiyan 2" in f_low or "ssj2" in f_low:
                candidates.append("gohan_adult_ssj2")
            elif "super saiyan" in f_low or "ssj" in f_low:
                candidates.append("gohan_adult_ssj")
            candidates.append("gohan_adult")
    elif fighter == "Vegeta":
        if saga_index <= 13:
            candidates.append("vegeta_saiyan")
        elif saga_index in (20, 21):
            candidates.extend(["vegeta_majin", "vegeta_ssj"])
        elif "super saiyan" in f_low:
            candidates.append("vegeta_ssj")
    elif fighter == "Future Trunks" and saga_index >= 16:
        candidates.append("future_trunks_armor")
    elif fighter == "Goten":
        if "super saiyan" in f_low:
            candidates.append("goten_ssj")
        candidates.append("goten")
    elif fighter == "Super Buu":
        if "buuhan" in f_low or "gohan absorbed" in f_low:
            candidates.append("buuhan")
        elif "buutenks" in f_low or "gotenks absorbed" in f_low:
            candidates.append("buutenks")
    elif fighter == "Gotenks":
        if "super saiyan 3" in f_low:
            candidates.extend(["gotenks_ssj3", "gotenks_ssj"])
        elif "super saiyan" in f_low:
            candidates.append("gotenks_ssj")
    elif fighter == "Vegito" and ("super" in f_low or "ssj" in f_low):
        candidates.append("vegito_ssj")
    elif fighter == "Zarbon" and "monster" in f_low:
        candidates.append("zarbon_monster")

    candidates.append(fighter_slug(fighter))
    for key in candidates:
        if key in portraits:
            return portraits[key]
    return None
