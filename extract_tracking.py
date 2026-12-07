import glob
import json
import os
import re
from pypdf import PdfReader

PDF_DIR = "pdf_input"
OUTPUT_JSON = "tracking_extracted.json"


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
    """
    يستخرج أرقام الخيول من الصفحة الأولى بالاعتماد على الأسماء والترتيب الظاهرين في النص.
    """
    numbers = {}
    lines = [ln.strip() for ln in page1_text.splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        m = re.match(r"^(\d{1,2})\s+([A-Z0-9'\-\. ]{2,})$", ln)
        if m:
            num = int(m.group(1))
            horse_name = re.sub(r"\s+", " ", m.group(2)).strip()
            if horse_name and not horse_name.startswith("TRONÇONS"):
                numbers[horse_name.upper()] = num
    return numbers


def parse_segments_from_text(text: str) -> list[dict]:
    """
    يستخرج المقاطع من نص صفحة الحصان بدقة:
    - labels: من سطر Tronçons de 200m (مثل 1600m ... 200m ARR)
    - Temps de parcours
    - Temps du tronçon
    - Vitesse moyenne (السطر المباشر بعد Vitesse moyenne)
    - Nombre de foulées
    """
    labels_match = re.search(
        r"Tronçons de 200m\s*\n\s*([^\n]+)", text, re.IGNORECASE
    )
    parcours_match = re.search(
        r"Temps de parcours\s*\n\s*([^\n]+)", text, re.IGNORECASE
    )
    troncon_match = re.search(
        r"Temps du tronçon\s*\n\s*([^\n]+)", text, re.IGNORECASE
    )
    vitesse_match = re.search(
        r"Vitesse moyenne\s*\n\s*([^\n]+)", text, re.IGNORECASE
    )
    foulees_match = re.search(
        r"Nombre de foulées\s*\n\s*([^\n]+)", text, re.IGNORECASE
    )

    if not labels_match:
        return []

    labels = labels_match.group(1).strip().split()
    parcours_vals = parcours_match.group(1).strip().split() if parcours_match else []
    troncon_vals = troncon_match.group(1).strip().split() if troncon_match else []
    vitesse_vals = vitesse_match.group(1).strip().split() if vitesse_match else []
    foulees_vals = foulees_match.group(1).strip().split() if foulees_match else []

    count = len(labels)
    segments = []
    for i in range(count):
        seg = {
            "segment": labels[i],
            "cumulative_time": parcours_vals[i] if i < len(parcours_vals) else None,
            "segment_time": troncon_vals[i] if i < len(troncon_vals) else None,
            "avg_speed": vitesse_vals[i] if i < len(vitesse_vals) else None,
            "strides": int(foulees_vals[i]) if i < len(foulees_vals) and foulees_vals[i].isdigit() else None,
        }
        segments.append(seg)
    return segments


def parse_horse_page(page_obj: dict, numbers_map: dict[str, int]) -> dict | None:
    text = page_obj["text"]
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
