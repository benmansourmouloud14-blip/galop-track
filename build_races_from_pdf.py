import glob
import json
import os
import re
from pathlib import Path
from pypdf import PdfReader

PDF_DIR = Path("pdfs")
OUTPUT_JSON = Path("races.json")
TRACKING_OUT_JSON = Path("tracking_extracted.json")

KNOWN_TRACKS = [
    "PARISLONGCHAMP", "CHANTILLY", "SAINT-CLOUD", "DEAUVILLE", "FONTAINEBLEAU",
    "MAISON-LAFFITTE", "COMPIEGNE", "COMPIÈGNE", "LYON-PARILLY", "LYON LA SOIE",
    "TOULOUSE", "BORDEAUX", "MARSEILLE-BORELY", "CAGNES-SUR-MER", "ANGERS",
    "NANTES", "STRASBOURG", "VICHY", "CLAIREFONTAINE", "ARGENTAN",
    "KHEMISSET", "ANFA", "MEKNES", "SETTAT"
]


def clean_or_dash(val) -> str:
    if val is None:
        return "-"
    s = re.sub(r"\s+", " ", str(val)).strip()
    return "-" if not s or s in {"-.", "--"} else s


def normalize_horse_key(name: str) -> str:
    s = clean_or_dash(name).upper()
    s = re.sub(r"\((?:AQ|FR|IRE|GB|GER|USA|ITY|SPA)\)", "", s)
    s = re.sub(r"\b(?:FR|IRE|GB|GER|USA|ITY|SPA)\b", "", s)
    s = re.sub(r"[^A-Z0-9\s'-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_text_from_pdf(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def detect_track(text: str) -> str:
    upper = text.upper()
    for tr in KNOWN_TRACKS:
        if re.search(rf"\b{re.escape(tr)}\b", upper):
            return tr.replace("COMPIÈGNE", "COMPIEGNE")
    return "-"


def detect_date(text: str) -> str:
    m = re.search(
        r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ]+\s+\d{4})\b",
        text,
        re.IGNORECASE,
    )
    return clean_or_dash(m.group(1) if m else None)


def extract_jockey_from_line(line: str, horse_name: str) -> str:
    idx = line.find(horse_name)
    if idx == -1:
        return "-"
    tail = line[idx + len(horse_name):].strip()
    m = re.match(
        r"^[\|\s\)\(Þ\*\~]*((?:Mme\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s*[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]{1,25})",
        tail,
    )
    if m:
        cand = clean_or_dash(m.group(1))
        if not re.fullmatch(r"\d+(?:,\d+)?\s*(?:kg|m)?", cand, re.IGNORECASE):
            return cand
    return "-"


def is_tracking_pdf(text: str) -> bool:
    return bool(
        re.search(r"(?i)\b(Statistiques Tracking|Données de tracking|Derniers 600m|Vitesse Max)\b", text)
    )


def parse_tracking_pdf(text: str, source_name: str) -> dict:
    """
    يستخرج سجلات التتبع من ملفات McLloyd / France Galop ويُرجع قاموساً
    مفتاحه normalize_horse_key(horse) وقيمته قائمة من السجلات (أحدث 8 كحد أقصى).
    لا يقوم بأي تقدير أو تقريب؛ أي خانة مفقودة تبقى '-'.
    """
    track = detect_track(text)
    race_date = detect_date(text)

    course_m = re.search(r"\b(C\d{1,2})\b", text, re.IGNORECASE)
    prix_m = re.search(r"(?im)\b(PRIX\s+[A-ZÀ-ÖØ-öø-ÿ0-9'\-\s]{2,45}?)(?=\s*(?:-|\d{3,4}m|\n|$))", text)
    race_label = " - ".join(
        [p for p in [clean_or_dash(course_m.group(1).upper() if course_m else None), clean_or_dash(prix_m.group(1) if prix_m else None)] if p != "-"]
    ) or source_name

    # حساب إجمالي عدد المشاركين الظاهر في جدول الملخص إن وُجد
    part_nums = re.findall(r"(?m)^\s*(\d{1,2})\s*\n\s*\(\d{1,2}\)", text)
    total_runners = str(len(set(part_nums))) if part_nums else "-"

    records_by_horse = {}

    # تقسيم البطاقات التفصيلية لكل حصان
    blocks = re.split(r"(?m)(?=Cheval\s*\n\s*\|\s*[A-Z0-9' -]+)", text)
    for blk in blocks[1:]:
        h_m = re.search(r"Cheval\s*\n\s*\|\s*([A-Z0-9' -]+)", blk)
        if not h_m:
            continue
        raw_horse = clean_or_dash(h_m.group(1))
        key = normalize_horse_key(raw_horse)
        if not key:
            continue

        jock_m = re.search(r"Jockey\s*\n\s*\|\s*([^\n]+)", blk)
        jockey = clean_or_dash(jock_m.group(1) if jock_m else None)

        rang_m = re.search(r"Rang d'arrivée\s*\n\s*\|\s*(\d{1,2})", blk)
        rang = rang_m.group(1).strip() if rang_m else "-"
        pos_runners = f"{rang}/{total_runners}" if (rang != "-" and total_runners != "-") else (rang if rang != "-" else "-")

        vmax_m = re.search(r"Vitesse maximale\s*\n\s*\|\s*(?:\([^\n]+\)\s*\n\s*)?(\d+(?:,\d+)?)", blk)
        v_max = clean_or_dash(vmax_m.group(1) if vmax_m else None)

        avg_m = re.search(r"Vitesse moyenne\s*\n\s*\|\s*(\d+(?:,\d+)?)", blk)
        avg_speed = clean_or_dash(avg_m.group(1) if avg_m else None)

        # أزمنة المقاطع كما تظهر حرفياً في النص
        times_all = re.findall(r"\b\d{2}:\d{2}\.\d{2}\b", blk)
        last_200m = times_all[-2] if len(times_all) >= 2 else "-"
        post_arr = times_all[-1] if len(times_all) >= 1 else "-"

        entry = {
            "date": race_date,
            "track": track,
            "race": race_label,
            "jockey": jockey,
            "pos_runners": pos_runners,
            "last_600m": "-",
            "last_400m": "-",
            "last_200m": last_200m,
            "post_arr": post_arr,
            "v_max": v_max,
            "avg_speed": avg_speed,
            "source_pdf": source_name,
        }
        records_by_horse.setdefault(key, []).append(entry)

    return records_by_horse


def parse_program_pdf(text: str, source_name: str) -> list[dict]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    track = detect_track(joined)
    race_date = detect_date(joined)
    reunion_m = re.search(r"\b(R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = clean_or_dash(reunion_m.group(1).upper() if reunion_m else "R1")

    course_splits = list(
        re.finditer(r"(?im)^(\d{1,2}(?:re|e|ème|º)\s+Course)\b", joined)
    )
    sections = []
    if course_splits:
        for i, match in enumerate(course_splits):
            start = match.start()
            end = course_splits[i + 1].start() if i + 1 < len(course_splits) else len(joined)
            sections.append((match.group(1).strip(), joined[start:end]))
    else:
        sections.append((Path(source_name).stem.upper(), joined))

    races = []
    for sec_label, sec_text in sections:
        sec_lines = [ln.strip() for ln in sec_text.splitlines() if ln.strip()]

        prix_m = re.search(
            r"(?im)\b(PRIX\s+[A-ZÀ-ÖØ-öø-ÿ0-9'\-\s]{2,45}?)(?=\s*(?:\(|Steeple|Haies|Plat|Dist\.|\n|$))",
            sec_text,
        )
        prix_title = clean_or_dash(prix_m.group(1) if prix_m else None)
        race_code = (
            f"{clean_or_dash(sec_label)} {prix_title}".strip()
            if prix_title != "-"
            else clean_or_dash(sec_label)
        )

        dist_m = re.search(r"\b(\d{3,4})\s*m\b", sec_text, re.IGNORECASE)
        distance = clean_or_dash(f"{dist_m.group(1)}m" if dist_m else None)

        horses = []
        seen_nums = set()

        for ln in sec_lines:
            if re.search(
                r"(?i)\b(Propriétaires|Entraîneurs|Origines|Engts|Forf\.|Référence:|Arrivée:|Code des Courses|LES JEUX)\b",
                ln,
            ):
                continue

            m_horse = re.search(
                r"(?:^|\|\s*|\s)(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ0-9\(\)\.'’\-]*(?:\s+[A-ZÀ-ÖØ-öø-ÿ0-9\(\)\.'’\-]+){0,4})",
                ln,
            )
            if not m_horse:
                continue

            h_num = clean_or_dash(m_horse.group(1))
            raw_horse = re.sub(r"[Þ\*~]+$", "", m_horse.group(2).strip()).strip()
            if re.fullmatch(r"(?:COURSE|PARTANTS|PRIX|EUROS|MÈTRES|METRES)", raw_horse, re.IGNORECASE):
                continue

            h_name = clean_or_dash(raw_horse)
            num_int = int(h_num) if h_num.isdigit() else -1
            if num_int < 1 or num_int > 30 or h_name == "-" or h_num in seen_nums:
                continue

            seen_nums.add(h_num)
            jockey = extract_jockey_from_line(ln, raw_horse)

            horses.append({
                "horse_num": h_num,
                "num": h_num,
                "horse": h_name,
                "pds": "-",
                "jockey": jockey,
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

        races.append({
            "track": track,
            "reunion": reunion,
            "race_code": race_code,
            "date": race_date,
            "distance": distance,
            "source_pdf": source_name,
            "horses": horses,
        })

    return races


def attach_tracking_history(races: list[dict], tracking_index: dict) -> list[dict]:
    for race in races:
        for h in race.get("horses", []):
            key = normalize_horse_key(h.get("horse", ""))
            hist = tracking_index.get(key, [])[:8]
            h["history"] = hist
            if hist:
                latest = hist[0]
                h["last_600m"] = clean_or_dash(latest.get("last_600m"))
                h["last_400m"] = clean_or_dash(latest.get("last_400m"))
                h["last_200m"] = clean_or_dash(latest.get("last_200m"))
                h["avg_speed"] = clean_or_dash(latest.get("avg_speed"))
            else:
                h["last_600m"] = "-"
                h["last_400m"] = "-"
                h["last_200m"] = "-"
                h["avg_speed"] = "-"
    return races


def load_existing_races(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def merge_races(existing: list[dict], incoming: list[dict]) -> list[dict]:
    merged_map = {}

    def race_key(r: dict) -> str:
        return f"{clean_or_dash(r.get('date'))}|{clean_or_dash(r.get('track'))}|{clean_or_dash(r.get('race_code'))}"

    for r in existing:
        merged_map[race_key(r)] = r
    for r in incoming:
        merged_map[race_key(r)] = r

    return list(merged_map.values())


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    tracking_index = {}
    program_races = []

    for pdf_path in pdf_files:
        text = extract_text_from_pdf(pdf_path)
        if is_tracking_pdf(text):
            found = parse_tracking_pdf(text, pdf_path.name)
            for k, recs in found.items():
                tracking_index.setdefault(k, []).extend(recs)
        else:
            program_races.extend(parse_program_pdf(text, pdf_path.name))

    # قص سجل كل حصان في فهرس التتبع إلى أحدث 8 سباقات كحد أقصى
    for k in tracking_index:
        tracking_index[k] = tracking_index[k][:8]

    updated_races = attach_tracking_history(program_races, tracking_index)
    existing_races = load_existing_races(OUTPUT_JSON)
    final_races = merge_races(existing_races, updated_races)

    # إعادة ربط أي سباقات مدمجة بسجل التتبع المحدّث دون تخمين
    final_races = attach_tracking_history(final_races, tracking_index)

    OUTPUT_JSON.write_text(
        json.dumps(final_races, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    TRACKING_OUT_JSON.write_text(
        json.dumps(tracking_index, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
