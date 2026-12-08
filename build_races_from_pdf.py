import json
import re
from pathlib import Path
from pypdf import PdfReader

CANDIDATE_DIRS = [Path("Pdf_input"), Path("pdf_input"), Path("PDF_INPUT")]
RACE_INPUT_FILE = Path("race_input.json")
OUTPUT_FILE = Path("races.json")

SKIP_LINE_PATTERNS = [
    r"^Propriétaires\b",
    r"^Arrivée\s*:",
    r"^\d+\s+Engts\b",
    r"^Parcours\s+n°",
    r"^Référence\s*:",
    r"^Pour\s+tous\b",
    r"^Seront\s+qualifiés\b",
    r"^Surcharges\b",
    r"^En\s+outre\b",
    r"^Opérations\s*:",
]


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


def horse_num_sort_key(horse_obj: dict):
    raw_num = str(horse_obj.get("horse_num") or horse_obj.get("num") or "").strip()
    m = re.search(r"\d+", raw_num)
    if m:
        return (0, int(m.group(0)), raw_num)
    return (1, 999999, raw_num)


def normalize_race_input_file(path: Path) -> list:
    if not path.exists() or not path.is_file():
        return []

    raw_text = path.read_text(encoding="utf-8").strip()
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

    horses.sort(key=horse_num_sort_key)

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


def is_valid_horse_name(name: str) -> bool:
    s = name.strip()
    if not s or len(s) < 2:
        return False
    if re.fullmatch(r"[\d\s,\.\-\+/]+", s):
        return False
    letters_only = re.sub(r"[^A-Za-zÀ-ÖØ-öø-ÿ]", "", s)
    return len(letters_only) >= 2


def clean_horse_suffix(raw_horse: str) -> str:
    s = re.sub(r"\s+", " ", raw_horse).strip()
    s = re.sub(r"\s*\((?:AQ|IRE|GB|GER|JPN|POL|SWI|FR)\)(?:[a-z]{1,3})?$", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"\s+(?:FRh|FRg|FR)$", "", s).strip()
    return s


def should_skip_line(line: str) -> bool:
    for pat in SKIP_LINE_PATTERNS:
        if re.search(pat, line, re.IGNORECASE):
            return True
    return False


def parse_horse_line(line: str, distance: str):
    if should_skip_line(line):
        return None

    # مطابقة الأسطر التي تبدأ برقم ترتيب + مالك + رقم حصان (1..25) + اسم حصان
    m = re.match(
        r"^\d{1,2}\s+.+?\s+([12]?\d)\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ0-9'\-\.\(\)\s]{1,40}?)(?=\s+(?:[A-ZÀ-ÖØ-öø-ÿ]\.\s*[A-ZÀ-ÖØ-öø-ÿ]|Mme\s+|M\.\s+|\d{2}(?:,\d)?\b|[HF]\s+(?:b\.|gr\.|al\.|n\.|bai|gris|alezan)\b|\s*$)",
        line,
    )
    if not m:
        return None

    h_num = clean_or_dash(m.group(1))
    horse_name = clean_horse_suffix(m.group(2))

    if not is_valid_horse_name(horse_name):
        return None

    jockey_match = re.search(
        r"\b((?:Mme\s+|M\.\s+)?[A-ZÀ-ÖØ-öø-ÿ]\.\s*[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]+(?:\s+(?:Jr|Sr))?)\b",
        line,
    )
    jockey = clean_or_dash(jockey_match.group(1) if jockey_match else None)

    perf_match = re.search(r"\b(\d{1,3}j(?:\s+(?:\(\d{2}\)\s*)?[0-9A-Za-z]+)+)\s*$", line)
    perf_str = perf_match.group(1).strip() if perf_match else "-"

    comment_parts = []
    if jockey != "-":
        comment_parts.append(f"J: {jockey}")
    if perf_str != "-":
        comment_parts.append(f"Perf: {perf_str}")
    comment_str = " | ".join(comment_parts) if comment_parts else "-"

    return {
        "horse_num": h_num,
        "num": h_num,
        "horse": clean_or_dash(horse_name),
        "pds": "-",
        "jockey": jockey,
        "jh": "-",
        "rest_days": "-",
        "arr_prt": "-",
        "last_6_races": perf_str,
        "last_600m": "-",
        "last_400m": "-",
        "last_200m": "-",
        "avg_speed": "-",
        "avg_earnings": "-",
        "avg_200m_6r": "-",
        "last_race_comment": comment_str,
        "distance": distance,
        "positions_history": [],
        "history": [],
    }


def detect_track(lines: list) -> str:
    for ln in lines[:15]:
        m_track = re.search(
            r"\b(PARISLONGCHAMP|PARIS-LONGCHAMP|CHANTILLY|SAINT-CLOUD|DEAUVILLE|FONTAINEBLEAU|MAISON-LAFFITTE|COMPIEGNE|COMPIÈGNE|LYON-PARILLY|LYON LA SOIE|TOULOUSE|BORDEAUX|MARSEILLE-BORELY|CAGNES-SUR-MER|ANGERS|NANTES|STRASBOURG|VICHY|CLAIREFONTAINE|ARGENTAN|KHEMISSET|ANFA|MEKNES|SETTAT)\b",
            ln,
            re.IGNORECASE,
        )
        if m_track:
            return m_track.group(1).upper()
    return "-"


def parse_races_from_pdf(pdf_path: Path) -> list:
    raw_text = extract_text_from_pdf(pdf_path)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    date_match = re.search(
        r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ]+\s+\d{4})\b",
        joined,
        re.IGNORECASE,
    )
    race_date = clean_or_dash(date_match.group(1) if date_match else None)

    reunion_match = re.search(r"\b(R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = clean_or_dash(reunion_match.group(1).upper() if reunion_match else "R1")
    track = detect_track(lines)

    course_starts = [
        m.start()
        for m in re.finditer(r"\b\d{1,2}e\s+Course\b[^\n]*", joined, re.IGNORECASE)
    ]

    blocks = []
    if len(course_starts) >= 2:
        for idx, start_pos in enumerate(course_starts):
            end_pos = course_starts[idx + 1] if idx + 1 < len(course_starts) else len(joined)
            blocks.append(joined[start_pos:end_pos])
    else:
        blocks.append(joined)

    extracted_races = []
    for idx, block in enumerate(blocks, start=1):
        b_lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        header_line = b_lines[0] if b_lines else pdf_path.stem.upper()

        dist_match = re.search(r"Dist\.\s*(\d[\d\s]{2,5})\s*m|\b(\d[\d\s]{2,5})\s*m\b", block, re.IGNORECASE)
        raw_dist = (dist_match.group(1) or dist_match.group(2)).replace(" ", "") if dist_match else None
        distance = clean_or_dash(f"{raw_dist}m" if raw_dist else None)

        horses = []
        seen_nums = set()
        for ln in b_lines:
            h_obj = parse_horse_line(ln, distance)
            if h_obj and h_obj["horse_num"] not in seen_nums:
                seen_nums.add(h_obj["horse_num"])
                horses.append(h_obj)

        horses.sort(key=horse_num_sort_key)

        extracted_races.append({
            "track": track,
            "reunion": reunion,
            "race_code": clean_or_dash(header_line if len(course_starts) >= 1 else pdf_path.stem.upper()),
            "date": race_date,
            "distance": distance,
            "source_pdf": pdf_path.name,
            "horses": horses,
        })

    return extracted_races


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
                races.extend(parse_races_from_pdf(pdf_file))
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

    for race in races:
        if isinstance(race.get("horses"), list):
            race["horses"].sort(key=horse_num_sort_key)

    payload = {"races": races}
    OUTPUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {OUTPUT_FILE} with {len(races)} race(s).")


if __name__ == "__main__":
    main()
