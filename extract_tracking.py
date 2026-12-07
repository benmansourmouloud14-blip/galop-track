import glob
import json
import os
import re
from pypdf import PdfReader

PDF_DIR = "pdf_input"
OUTPUT_JSON = "tracking_extracted.json"

TIME_RE = re.compile(r"^\d{2}:\d{2}\.\d{2}$")
SPEED_RE = re.compile(r"^\d+(?:,\d+)?$")
INT_RE = re.compile(r"^\d+$")
POINT_RE = re.compile(r"^(?:DEP|\d+m|ARR)$", re.IGNORECASE)


def extract_pages_text(pdf_path: str) -> list[dict]:
    reader = PdfReader(pdf_path)
    pages = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        pages.append({"page": idx, "text": txt})
    return pages


def parse_race_info(text: str, pdf_filename: str) -> dict:
    track = None
    m_track = re.search(
        r"Statistiques Tracking\s*\n\s*([A-ZÀ-Ÿ\-\s']+?)\s*\n",
        text,
        re.MULTILINE,
    )
    if m_track:
        track = m_track.group(1).strip()

    date_val = None
    m_date = re.search(
        r"((?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+\d{1,2}\s+[a-zà-ÿ]+\s+\d{4})",
        text,
        re.IGNORECASE,
    )
    if m_date:
        date_val = m_date.group(1).strip()

    race_code = None
    distance = None
    m_race_dist = re.search(
        r"\b(C\d+|G\d+|Listed|L)\b.*?(\d{3,4})\s*m",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if m_race_dist:
        race_code = m_race_dist.group(1).upper()
        distance = int(m_race_dist.group(2))

    return {
        "source": "France Galop",
        "pdf": pdf_filename,
        "date": date_val,
        "track": track,
        "race": race_code,
        "distance": distance,
    }


def parse_horse_numbers_from_page1(page1_text: str) -> dict[str, int]:
    numbers = {}
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in page1_text.splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        if re.match(r"^\d{1,2}$", ln) and i + 2 < len(lines):
            if re.match(r"^\(\d+\)$", lines[i + 1]):
                horse_name = lines[i + 2].upper()
                numbers[horse_name] = int(ln)
    return numbers


def parse_segments_from_text(text: str) -> list[dict]:
    """
    يستخرج المقاطع من الكتل العمودية في صفحات tracking لـ France Galop:
    كل مقطع يظهر بعد "Position en course" كـ:
    from_pt -> to_pt -> cumulative_time -> segment_time -> avg_speed -> strides
    """
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]

    start_idx = 0
    for idx, ln in enumerate(lines):
        if ln.lower() == "course" and idx > 0 and lines[idx - 1].lower() == "en":
            start_idx = idx + 1
            break

    segments = []
    i = start_idx
    n = len(lines)

    while i + 5 < n:
        p_from = lines[i]
        p_to = lines[i + 1]
        t_cum = lines[i + 2]
        t_seg = lines[i + 3]
        spd = lines[i + 4]
        strides = lines[i + 5]

        if (
            POINT_RE.match(p_from)
            and POINT_RE.match(p_to)
            and TIME_RE.match(t_cum)
            and TIME_RE.match(t_seg)
            and SPEED_RE.match(spd)
            and INT_RE.match(strides)
        ):
            segments.append({
                "segment": f"{p_from}-{p_to}",
                "from": p_from,
                "to": p_to,
                "cumulative_time": t_cum,
                "segment_time": t_seg,
                "avg_speed": spd,
                "strides": int(strides),
            })
            i += 6
        else:
            i += 1

    return segments


def parse_horse_page(page_obj: dict, numbers_map: dict[str, int]) -> dict | None:
    text = page_obj["text"]
    if "Données de tracking" not in text:
        return None

    m_horse = re.search(r"\bCheval\s+([^\n]+)", text)
    if not m_horse:
        return None

    horse_name = re.sub(r"\s+", " ", m_horse.group(1)).strip()

    m_jockey = re.search(r"\bJockey\s+([^\n]+)", text)
    jockey = re.sub(r"\s+", " ", m_jockey.group(1)).strip() if m_jockey else None

    m_rank = re.search(r"\bRang d'arrivée\s+(\d+)", text)
    rank = int(m_rank.group(1)) if m_rank else None

    m_time = re.search(r"\bTemps de parcours\s+([0-9:.]+)", text)
    official_time = m_time.group(1).strip() if m_time else None

    m_max_spd = re.search(r"\bVitesse maximale\s+([0-9,.\s]+)", text)
    max_speed = None
    if m_max_spd:
        m_num = re.search(r"(\d+[,\.]\d+)", m_max_spd.group(1))
        if m_num:
            max_speed = m_num.group(1)

    m_fast_seg = re.search(r"\bTronçon le plus rapide\s+([0-9:.]+)", text)
    fastest_segment = m_fast_seg.group(1).strip() if m_fast_seg else None

    segments = parse_segments_from_text(text)
    number = numbers_map.get(horse_name.upper())

    return {
        "number": number,
        "horse": horse_name,
        "jockey": jockey,
        "rank": rank,
        "official_time": official_time,
        "max_speed": max_speed,
        "fastest_segment": fastest_segment,
        "segments": segments,
        "source_page": page_obj["page"],
        "original_text": text,
    }


def find_pdf_files() -> list[str]:
    pdfs = []
    if os.path.isdir(PDF_DIR):
        pdfs.extend(sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf"))))
    if not pdfs:
        pdfs.extend(sorted(glob.glob("*.pdf")))
    return pdfs


def main() -> None:
    pdf_files = find_pdf_files()
    races = []
    total_horses = 0
    total_segments = 0

    for pdf_path in pdf_files:
        pages = extract_pages_text(pdf_path)
        if not pages:
            continue

        first_text = pages[0]["text"]
        race_info = parse_race_info(first_text, os.path.basename(pdf_path))
        numbers_map = parse_horse_numbers_from_page1(first_text)

        horses = []
        for p in pages:
            horse_data = parse_horse_page(p, numbers_map)
            if horse_data:
                horses.append(horse_data)
                total_horses += 1
                total_segments += len(horse_data["segments"])

        races.append({
            "race_info": race_info,
            "horses": horses,
            "pages": pages,
        })

    result = {
        "source": "France Galop",
        "race_count": len(races),
        "horse_count": total_horses,
        "segment_count": total_segments,
        "races": races,
        "pages": races[0]["pages"] if races else [],
    }

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(
        f"Done: {len(races)} races, {total_horses} horses, {total_segments} segments -> {OUTPUT_JSON}"
    )


if __name__ == "__main__":
    main()
