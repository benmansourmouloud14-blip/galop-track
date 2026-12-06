
import re
import json
import sys
from pathlib import Path

import pdfplumber

INPUT_DIR = Path("pdf_input")
OUTPUT_FILE = Path("tracking_extracted.json")


def clean(value):
    return re.sub(r"\s+", " ", value or "").strip()


def find(pattern, text, flags=re.I):
    m = re.search(pattern, text, flags)
    return clean(m.group(1)) if m else None


def extract_horse(text):
    horse = find(
        r"Cheval\s+(.+?)\s+Jockey",
        text
    )
    if not horse:
        return None

    jockey = find(
        r"Jockey\s+(.+?)\s+Rang d'arriv[ée]e",
        text
    )

    rank = find(
        r"Rang d'arriv[ée]e\s+(\d+)",
        text
    )

    official_time = find(
        r"Temps de parcours\s+([\d:.,'\"]+)",
        text
    )

    max_speed = find(
        r"Vitesse maximale\s+([\d,.]+)",
        text
    )

    fastest = find(
        r"Tronçon le plus rapide\s+([\d:.,'\"]+)",
        text
    )

    number = find(
        r"(?:N°|Numéro|No)\s*[:.]?\s*(\d{1,2})",
        text
    )

    return {
        "number": int(number) if number else None,
        "horse": horse,
        "jockey": jockey,
        "rank": int(rank) if rank else None,
        "official_time": official_time,
        "max_speed": max_speed,
        "fastest_segment": fastest,
    }


def extract_segments(text):
    segments = []

    # Keep original tracking text intact.
    marker = re.search(
        r"Donn[ée]es de tracking",
        text,
        re.I
    )

    if not marker:
        return segments

    tracking_text = text[marker.end():]

    pattern = re.compile(
        r"(DEP|ARR|\d{3,4}\s*m)\s+"
        r"(DEP|ARR|\d{3,4}\s*m)\s+"
        r"(\d{1,2}:\d{2}[.,]\d{2}|"
        r"\d{1,2}'\d{2}[.,]\d{2}|"
        r"\d{1,2}[.,]\d{2})\s+"
        r"(\d{1,2}:\d{2}[.,]\d{2}|"
        r"\d{1,2}'\d{2}[.,]\d{2}|"
        r"\d{1,2}[.,]\d{2})\s+"
        r"([\d]+[.,]?[\d]*)\s+"
        r"(\d+)",
        re.I
    )

    for m in pattern.finditer(tracking_text):
        segments.append({
            "from": clean(m.group(1)),
            "to": clean(m.group(2)),
            "passage_time": m.group(3),
            "segment_time": m.group(4),
            "average_speed": m.group(5),
            "strides": m.group(6)
        })

    return segments


def extract_race_info(text, filename):
    date = find(
        r"(\d{2}/\d{2}/\d{4})",
        text
    )

    distance = find(
        r"(\d{3,4})\s*m(?:ètres)?",
        text
    )

    race = find(
        r"\b(C\d+)\b",
        text
    )

    return {
        "source": "France Galop",
        "pdf": filename,
        "date": date,
        "track": None,
        "race": race,
        "distance": int(distance) if distance else None
    }


def process_pdf(pdf_path):
    print("Reading:", pdf_path.name)

    horses = []
    pages_data = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, 1):
            text = page.extract_text(
                layout=True
            ) or ""

            pages_data.append({
                "page": page_number,
                "text": text
            })

            info = extract_horse(text)

            if info:
                info["segments"] = extract_segments(text)
                info["source_page"] = page_number
                info["original_text"] = text
                horses.append(info)

    full_text = "\n".join(
        p["text"] for p in pages_data
    )

    race_info = extract_race_info(
        full_text,
        pdf_path.name
    )

    # Preserve the complete extracted page text
    # so no source information is silently discarded.
    return {
        "race_info": race_info,
        "horses": horses,
        "pages": pages_data
    }


def main():
    if len(sys.argv) > 1:
        files = [Path(p) for p in sys.argv[1:]]
    else:
        files = sorted(INPUT_DIR.glob("*.pdf"))

    if not files:
        print("ERROR: No PDF files found in pdf_input")
        sys.exit(1)

    all_races = []
    total_horses = 0
    total_segments = 0

    for pdf_path in files:
        if not pdf_path.exists():
            print("Missing:", pdf_path)
            continue

        try:
            race = process_pdf(pdf_path)

            total_horses += len(race["horses"])
            count = sum(
                len(h["segments"])
                for h in race["horses"]
            )
            total_segments += count

            print(
                "Horses:", len(race["horses"]),
                "| Segments:", count
            )

            all_races.append(race)

        except Exception as error:
            print("ERROR:", pdf_path.name, str(error))

    output = {
        "source": "France Galop",
        "race_count": len(all_races),
        "horse_count": total_horses,
        "segment_count": total_segments,
        "races": all_races
    }

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            output,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("==============================")
    print("RACES:", len(all_races))
    print("HORSES:", total_horses)
    print("SEGMENTS:", total_segments)
    print("JSON:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
