import json
import re
from pathlib import Path
from pypdf import PdfReader

CANDIDATE_DIRS = [Path("Pdf_input"), Path("pdf_input"), Path("PDF_INPUT")]
RACE_INPUT_FILE = Path("race_input.json")
OUTPUT_FILE = Path("races.json")


def clean_or_dash(val):
    if val is None:
        return "-"
    s = str(val).strip()
    return s if s else "-"


def find_input_dir() -> Path:
    for d in CANDIDATE_DIRS:
        if d.exists() and d.is_dir():
            return d
    return CANDIDATE_DIRS[0]


def normalize_race_input_file(path: Path) -> list:
    if not path.exists() or not path.is_file():
        return []

    raw_text = path.read_text(encoding="utf-8").strip()
    # إصلاح حالة إذا كان الملف يبدأ بـ "Race_info": { بدون قوس فتح خارجي
    if raw_text.startswith('"Race_info"') or raw_text.startswith('"race_info"'):
        raw_text = "{" + raw_text + "}"

    data = json.loads(raw_text)
    info = data.get("race_info") or data.get("Race_info") or {}
    raw_horses = data.get("races") or []

    race_date = clean_or_dash(info.get("date"))
    track = clean_or_dash(info.get("track"))
    distance = clean_or_dash(info.get("distance"))
    conditions = clean_or_dash(info.get("conditions"))
    details = clean_or_dash(info.get("details"))

    horses = []
    for h in raw_horses:
        if not isinstance(h, dict):
            continue

        num_val = clean_or_dash(h.get("num"))
        horse_name = clean_or_dash(h.get("horse"))
        pds_val = clean_or_dash(h.get("pds"))
        jockey_val = clean_or_dash(h.get("jockey"))
        jh_val = clean_or_dash(h.get("jh"))
        rest_val = clean_or_dash(h.get("rest_days"))
        arr_prt_val = clean_or_dash(h.get("arr_prt"))
        last_6_val = clean_or_dash(h.get("last_6_races") or h.get("last_8_races"))
        last_600_val = clean_or_dash(h.get("last_600m"))
        last_400_val = clean_or_dash(h.get("last_400m"))
        last_200_val = clean_or_dash(h.get("last_200m"))

        pos_hist = h.get("positions_history")
        history_items = pos_hist if isinstance(pos_hist, list) and pos_hist else []

        comment_parts = []
        if pds_val != "-":
            comment_parts.append(pds_val)
        if jockey_val != "-":
            comment_parts.append(f"J: {jockey_val}")
        if arr_prt_val != "-":
            comment_parts.append(f"Arr: {arr_prt_val}")
        comment_str = " | ".join(comment_parts) if comment_parts else "-"

        horses.append({
            "horse_num": num_val,
            "num": num_val,
            "horse": horse_name,
            "pds": pds_val,
            "jockey": jockey_val,
            "jh": jh_val,
            "rest_days": rest_val,
            "arr_prt": arr_prt_val,
            "last_6_races": last_6_val,
            "last_600m": last_600_val,
            "last_400m": last_400_val,
            "last_200m": last_200_val,
            "avg_speed": "-",
            "avg_earnings": "-",
            "avg_200m_6r": "-",
            "last_race_comment": comment_str,
            "distance": distance,
            "positions_history": history_items,
            "history": history_items,
        })

    return [{
        "track": track,
        "reunion": "R1",
        "race_code": clean_or_dash(info.get("time")) if str(info.get("time") or "").strip() else "RACE_INPUT",
        "date": race_date,
        "distance": distance,
        "conditions": conditions,
        "details": details,
        "source_file": path.name,
        "horses": horses,
    }]


def extract_text_from_pdf(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    parts = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            parts.append(txt)
    return "\n".join(parts)


def parse_race_from_pdf(pdf_path: Path) -> dict:
    raw_text = extract_text_from_pdf(pdf_path)
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    date_match = re.search(
        r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ]+\s+\d{4})\b",
        joined,
        re.IGNORECASE,
    )
    race_date = clean_or_dash(date_match.group(1) if date_match else None)

    dist_match = re.search(r"\b(\d{3,4})\s*m\b", joined, re.IGNORECASE)
    distance = clean_or_dash(f"{dist_match.group(1)}m" if dist_match else None)

    reunion_match = re.search(r"\b(R\d{1,2})\b", joined, re.IGNORECASE)
    course_match = re.search(r"\b(C\d{1,2})\b", joined, re.IGNORECASE)
    reunion = clean_or_dash(reunion_match.group(1).upper() if reunion_match else "R1")
    race_code = clean_or_dash(course_match.group(1).upper() if course_match else pdf_path.stem.upper())

    track = "-"
    for ln in lines[:8]:
        m_track = re.search(
            r"\b(PARISLONGCHAMP|CHANTILLY|SAINT-CLOUD|DEAUVILLE|FONTAINEBLEAU|MAISON-LAFFITTE|COMPIEGNE|COMPIÈGNE|LYON-PARILLY|LYON LA SOIE|TOULOUSE|BORDEAUX|MARSEILLE-BORELY|CAGNES-SUR-MER|ANGERS|NANTES|STRASBOURG|VICHY|CLAIREFONTAINE|ARGENTAN|KHEMISSET|ANFA|MEKNES|SETTAT)\b",
            ln,
            re.IGNORECASE,
        )
        if m_track:
            track = m_track.group(1).upper()
            break

    horses = []
    for ln in lines:
        m_horse = re.match(r"^#?(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ0-9\s'\-\.]{1,35})$", ln)
        if m_horse:
            h_num = clean_or_dash(m_horse.group(1))
            h_name = clean_or_dash(m_horse.group(2))
            horses.append({
                "horse_num": h_num,
                "num": h_num,
                "horse": h_name,
                "pds": "-",
                "jockey": "-",
                "jh": "-",
                "rest_days": "-",
                "arr_prt": "-",
                "last_6_races": "-",
                "last_600m": "-",
                "last_400m": "-",
                "last_200m": "-",
                "avg_speed": "-",
                "avg_earnings": "-",
                "avg_200m_6r": "-",
                "last_race_comment": "-",
                "distance": distance,
                "positions_history": [],
                "history": [],
            })

    return {
        "track": track,
        "reunion": reunion,
        "race_code": race_code,
        "date": race_date,
        "distance": distance,
        "source_pdf": pdf_path.name,
        "horses": horses,
    }


def main():
    races = []

    try:
        races.extend(normalize_race_input_file(RACE_INPUT_FILE))
    except Exception:
        pass

    input_dir = find_input_dir()
    if input_dir.exists() and input_dir.is_dir():
        pdf_files = sorted(
            [p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"],
            key=lambda p: p.name.lower(),
        )
        for pdf_file in pdf_files:
            try:
                races.append(parse_race_from_pdf(pdf_file))
            except Exception:
                races.append({
                    "track": "-",
                    "reunion": "R1",
                    "race_code": clean_or_dash(pdf_file.stem.upper()),
                    "date": "-",
                    "distance": "-",
                    "source_pdf": pdf_file.name,
                    "horses": [],
                })

    payload = {"races": races}
    OUTPUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {OUTPUT_FILE} with {len(races)} race(s).")


if __name__ == "__main__":
    main()
