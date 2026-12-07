import json
import os
from pathlib import Path


def clean_val(v):
    if v is None:
        return "-"
    s = str(v).strip()
    return "-" if s == "" else s


def load_json_safe(path_str):
    p = Path(path_str)
    if not p.exists():
        return None
    try:
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def normalize_races(raw_obj):
    if raw_obj is None:
        return []

    if isinstance(raw_obj, dict) and isinstance(raw_obj.get("races"), list):
        source_races = raw_obj["races"]
    elif isinstance(raw_obj, list):
        source_races = raw_obj
    elif isinstance(raw_obj, dict):
        source_races = [raw_obj]
    else:
        return []

    normalized = []
    for idx, r in enumerate(source_races):
        if not isinstance(r, dict):
            continue
        header = r.get("header") if isinstance(r.get("header"), dict) else {}
        reunion = clean_val(r.get("reunion") or header.get("reunion") or f"R{idx + 1}")

        norm_header = {
            "track": clean_val(header.get("track") or r.get("track") or r.get("hippodrome")),
            "date": clean_val(header.get("date") or r.get("date")),
            "race": clean_val(header.get("race") or r.get("race") or r.get("course") or f"C{idx + 1}"),
            "distance": clean_val(header.get("distance") or r.get("distance")),
            "race_type": clean_val(header.get("race_type") or r.get("race_type") or r.get("type")),
            "surface": clean_val(header.get("surface") or r.get("surface")),
        }

        raw_rows = r.get("rows") if isinstance(r.get("rows"), list) else []
        norm_rows = []
        for row in raw_rows:
            if not isinstance(row, dict):
                continue
            norm_rows.append({
                "N°": clean_val(row.get("N°") if "N°" in row else row.get("number")),
                "CHEVAL": clean_val(row.get("CHEVAL") if "CHEVAL" in row else row.get("horse")),
                "HIST_COUNT": clean_val(row.get("HIST_COUNT") if "HIST_COUNT" in row else row.get("histCount")),
                "MOY VTS": clean_val(row.get("MOY VTS") if "MOY VTS" in row else row.get("moyVts")),
                "MOY G.": clean_val(row.get("MOY G.") if "MOY G." in row else row.get("moyG")),
                "MOY 200M": clean_val(row.get("MOY 200M") if "MOY 200M" in row else row.get("moy200m")),
                "200M +/-100": clean_val(row.get("200M +/-100") if "200M +/-100" in row else row.get("seg200Pm100")),
                "J/H": clean_val(row.get("J/H") if "J/H" in row else row.get("jh")),
                "COMMENTAIRE": clean_val(row.get("COMMENTAIRE") if "COMMENTAIRE" in row else row.get("commentaire")),
            })

        normalized.append({
            "id": clean_val(r.get("id") or f"race_{idx + 1}"),
            "reunion": reunion,
            "header": norm_header,
            "rows": norm_rows,
        })

    return normalized


def main():
    candidates = [
        "tracking_extracted.json",
        "races.json",
        "race_input.json",
    ]

    races = []
    for name in candidates:
        data = load_json_safe(name)
        races = normalize_races(data)
        if races:
            break

    os.makedirs("data", exist_ok=True)
    out_path = Path("data/synthese.json")
    payload = {"races": races}

    with out_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Wrote {out_path} with {len(races)} races.")


if __name__ == "__main__":
    main()
