
import glob
import json
import re
from datetime import datetime
from pathlib import Path

FR_MONTHS = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4,
    "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
    "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12
}

def parse_fr_date(date_str: str) -> datetime:
    if not date_str:
        return datetime.min
    m = re.search(r"(\d{1,2})\s+([a-zéûôàè]+)\s+(\d{4})", str(date_str).lower())
    if not m:
        return datetime.min
    return datetime(int(m.group(3)), FR_MONTHS.get(m.group(2), 1), int(m.group(1)))

def norm_text(val) -> str:
    return re.sub(r"\s+", " ", str(val or "").strip().upper())

def parse_time_sec(t_str):
    if not t_str or t_str == "-":
        return None
    parts = str(t_str).strip().split(":")
    try:
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        if len(parts) == 1:
            return float(parts[0])
    except ValueError:
        return None
    return None

def parse_float_val(val):
    if val is None or val == "-":
        return None
    try:
        return float(str(val).replace(",", ".").strip())
    except ValueError:
        return None

def extract_200m_arr(horse_obj: dict):
    for seg in horse_obj.get("segments", []):
        if seg.get("segment") == "200m-ARR" or (seg.get("from") == "200m" and seg.get("to") == "ARR"):
            st = seg.get("segment_time")
            if st is not None and str(st).strip() != "":
                return str(st).strip()
    return None

def load_all_raw_races(raw_dir: str = "raw_tracking"):
    races = []
    for file_path in sorted(glob.glob(f"{raw_dir}/*.json")):
        with open(file_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if isinstance(payload, dict) and isinstance(payload.get("races"), list):
            races.extend(payload["races"])
        elif isinstance(payload, dict) and "race_info" in payload:
            races.append(payload)
        elif isinstance(payload, list):
            races.extend(payload)
    return races

def build_fast_output(raw_dir: str = "raw_tracking", current_race_path: str = "current_race.json"):
    all_races = load_all_raw_races(raw_dir)
    indexed = list(enumerate(all_races))
    indexed.sort(key=lambda pair: (parse_fr_date(pair[1].get("race_info", {}).get("date", "")), pair[0]), reverse=True)

    history_index = {}
    for _, race in indexed:
        r_info = race.get("race_info", {})
        r_date = r_info.get("date", "-")
        r_track = r_info.get("track", "-")
        r_code = r_info.get("race", "-")
        r_dist = r_info.get("distance")

        for h in race.get("horses", []):
            h_key = norm_text(h.get("horse", ""))
            if not h_key:
                continue
            seg_200 = extract_200m_arr(h)
            history_index.setdefault(h_key, []).append({
                "date": r_date,
                "track": r_track,
                "race": r_code,
                "distance": r_dist,
                "rank": h.get("rank", "-"),
                "jockey": h.get("jockey", "-"),
                "official_time": h.get("official_time", "-"),
                "max_speed": h.get("max_speed", "-"),
                "seg_200m_arr": seg_200 if seg_200 else "-"
            })

    current_race = None
    if Path(current_race_path).exists():
        with open(current_race_path, "r", encoding="utf-8") as f:
            current_race = json.load(f)
    elif indexed:
        latest_info = indexed[0][1].get("race_info", {})
        current_race = {
            "track": latest_info.get("track", "-"),
            "date": latest_info.get("date", "-"),
            "race": latest_info.get("race", "-"),
            "distance": latest_info.get("distance"),
            "horses": indexed[0][1].get("horses", [])
        }
    else:
        current_race = {"track": "-", "date": "-", "race": "-", "distance": None, "horses": []}

    r_dist = current_race.get("distance")
    rows = []
    for entry in current_race.get("horses", []):
        h_name = entry.get("horse", "-")
        h_key = norm_text(h_name)
        j_key = norm_text(entry.get("jockey", ""))

        hist_8 = history_index.get(h_key, [])[:8]

        vts_list = [v for v in (parse_float_val(item.get("max_speed")) for item in hist_8) if v is not None]
        moy_vts = f"{sum(vts_list) / len(vts_list):.2f}" if vts_list else "-"

        secs_200 = [s for s in (parse_time_sec(item.get("seg_200m_arr")) for item in hist_8[:6]) if s is not None]
        moy_200m = f"{sum(secs_200) / len(secs_200):.2f}s" if secs_200 else "-"

        seg_200_pm_100 = "-"
        if isinstance(r_dist, (int, float)):
            for item in hist_8:
                d = item.get("distance")
                if isinstance(d, (int, float)) and abs(r_dist - d) <= 100 and item.get("seg_200m_arr") not in (None, "-"):
                    seg_200_pm_100 = item["seg_200m_arr"]
                    break

        jh = "-"
        if j_key:
            for item in hist_8:
                if norm_text(item.get("jockey", "")) == j_key and item.get("rank") not in (None, "", "-"):
                    jh = item["rank"]
                    break

        rows.append({
            "N°": entry.get("number", "-"),
            "CHEVAL": h_name,
            "HIST_COUNT": f"({len(hist_8)}/8)",
            "JOCKEY": entry.get("jockey", "-"),
            "MOY VTS": moy_vts,
            "MOY G.": "-",
            "MOY 200M": moy_200m,
            "200M +/-100": seg_200_pm_100,
            "J/H": jh,
            "COMMENTAIRE": "-",
            "history_8": hist_8
        })

    out_obj = {
        "updated_at": datetime.utcnow().strftime("%d/%m/%Y %H:%M:%S"),
        "header": {
            "track": current_race.get("track", "-"),
            "date": current_race.get("date", "-"),
            "race": current_race.get("race", "-"),
            "distance": r_dist
        },
        "races_count": len(all_races),
        "rows": rows
    }

    Path("data").mkdir(parents=True, exist_ok=True)
    with open("data/synthese.json", "w", encoding="utf-8") as out:
        json.dump(out_obj, out, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    build_fast_output()
    print("تم التحديث السريع في data/synthese.json")
