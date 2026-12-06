
import re
import json
import sys
import urllib.request
from pathlib import Path

import pdfplumber

PDF_URL = (
    "https://www7.france-galop.com/"
    "Casaques/Tracking/20261205CHA01_last_times_fr.pdf"
)

def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def extract_tracking(pdf_path):
    results = []

    with pdfplumber.open(pdf_path) as pdf:

        pages = [
            page.extract_text() or ""
            for page in pdf.pages
        ]

        # Extract race information
        first_page = pages[0]

        race_info = {
            "source": "France Galop",
            "pdf": Path(pdf_path).name,
            "pages": len(pdf.pages),
            "track": "CHANTILLY",
            "date": "05/12/2026",
            "race": "C1",
            "distance": 1600
        }

        # Horse numbers and names from summary page
        horse_numbers = {}

        lines = first_page.splitlines()

        for i in range(len(lines) - 2):
            number = lines[i].strip()
            corde = lines[i + 1].strip()
            horse = lines[i + 2].strip()

            if (
                number.isdigit()
                and re.fullmatch(r"\(\d+\)", corde)
                and re.fullmatch(r"[A-ZÀ-Ÿ][A-ZÀ-Ÿ '\-]+", horse)
            ):
                horse_numbers[horse] = int(number)

        # Extract individual horse pages
        for page_number, text in enumerate(pages[1:], start=2):

            horse_match = re.search(
                r"Cheval\s+(.+?)\s+Jockey",
                text
            )

            if not horse_match:
                continue

            horse = clean(horse_match.group(1))

            jockey_match = re.search(
                r"Jockey\s+(.+?)\s+Rang d'arrivée",
                text
            )

            rank_match = re.search(
                r"Rang d'arrivée\s+(\d+)",
                text
            )

            time_match = re.search(
                r"Temps de parcours\s+(\d+:\d+\.\d+)",
                text
            )

            speed_match = re.search(
                r"Vitesse maximale\s+([\d,]+)",
                text
            )

            fast_match = re.search(
                r"Tronçon le plus rapide\s+(\d+:\d+\.\d+)",
                text
            )

            # Extract 200m segments
            normalized = clean(text)

            segment_pattern = (
                r"(DEP|\d+m)\s+"
                r"(ARR|\d+m)\s+"
                r"(\d{2}:\d{2}\.\d{2})\s+"
                r"(\d{2}:\d{2}\.\d{2})\s+"
                r"([\d,]+)\s+(\d+)"
            )

            segments = []

            for match in re.finditer(
                segment_pattern, normalized
            ):
                segments.append({
                    "from": match.group(1),
                    "to": match.group(2),
                    "cumulative_time": match.group(3),
                    "segment_time": match.group(4),
                    "average_speed": match.group(5),
                    "strides": int(match.group(6))
                })

            results.append({
                "number": horse_numbers.get(horse),
                "horse": horse,
                "jockey": (
                    clean(jockey_match.group(1))
                    if jockey_match else None
                ),
                "rank": (
                    int(rank_match.group(1))
                    if rank_match else None
                ),
                "official_time": (
                    time_match.group(1)
                    if time_match else None
                ),
                "max_speed": (
                    speed_match.group(1).replace(",", ".")
                    if speed_match else None
                ),
                "fastest_segment": (
                    fast_match.group(1)
                    if fast_match else None
                ),
                "segments": segments,
                "source_page": page_number,
                "original_text": text
            })

    return {
        "race_info": race_info,
        "horses": results
    }


if __name__ == "__main__":

    pdf_path = sys.argv[1] if len(sys.argv) > 1 else "tracking.pdf"

    if pdf_path == "--download":
        pdf_path = "tracking.pdf"

        urllib.request.urlretrieve(
            PDF_URL,
            pdf_path
        )

    if not Path(pdf_path).exists():
        print("ERROR: PDF not found:", pdf_path)
        sys.exit(1)

    data = extract_tracking(pdf_path)

    output_file = "tracking_extracted.json"

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("Extraction completed:", output_file)
    print("Pages:", data["race_info"]["pages"])
    print("Horses extracted:", len(data["horses"]))

    for horse in data["horses"]:
        print(
            horse["number"],
            horse["horse"],
            "Segments:",
            len(horse["segments"])
        )
