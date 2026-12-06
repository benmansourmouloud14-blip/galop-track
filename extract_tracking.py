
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


def extract_number(summary, horse):
    pattern = (
        r"(\d+)\s*\(\d+\)\s*"
        + re.escape(horse)
    )
    match = re.search(pattern, clean(summary), re.I)
    return int(match.group(1)) if match else None


def extract_segments(text):
    marker = re.search(
        r"Données de tracking",
        text,
        re.I
    )

    if not marker:
        return []

    section = text[marker.end():]

    token_pattern = (
        r"DEP|ARR|\d{3,4}m|"
        r"\d{2}:\d{2}\.\d{2}|"
        r"\d+(?:[,.]\d+)?"
    )

    tokens = re.findall(
        token_pattern,
        section,
        re.I
    )

    segments = []
    i = 0

    while i + 5 < len(tokens):

        start = tokens[i]
        end = tokens[i + 1]
        cumulative = tokens[i + 2]
        duration = tokens[i + 3]
        speed = tokens[i + 4]
        strides = tokens[i + 5]

        valid_positions = (
            start == "DEP"
            or re.fullmatch(r"\d{3,4}m", start)
        )

        valid_end = (
            end == "ARR"
            or re.fullmatch(r"\d{3,4}m", end)
        )

        valid_times = (
            re.fullmatch(
                r"\d{2}:\d{2}\.\d{2}",
                cumulative
            )
            and re.fullmatch(
                r"\d{2}:\d{2}\.\d{2}",
                duration
            )
        )

        valid_speed = re.fullmatch(
            r"\d+(?:[,.]\d+)?",
            speed
        )

        valid_strides = strides.isdigit()

        if (
            valid_positions
            and valid_end
            and valid_times
            and valid_speed
            and valid_strides
        ):
            segments.append({
                "from": start,
                "to": end,
                "cumulative_time": cumulative,
                "segment_time": duration,
                "average_speed": float(
                    speed.replace(",", ".")
                ),
                "strides": int(strides)
            })

            i += 6
        else:
            i += 1

    return segments


def extract_tracking(pdf_path):

    results = []

    with pdfplumber.open(pdf_path) as pdf:

        pages = [
            page.extract_text() or ""
            for page in pdf.pages
        ]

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

        for page_number, text in enumerate(
            pages[1:],
            start=2
        ):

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

            segments = extract_segments(text)

            results.append({
                "number": extract_number(
                    first_page,
                    horse
                ),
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
                "source_page": page_number
            })

    return {
        "race_info": race_info,
        "horses": results
    }


if __name__ == "__main__":

    pdf_path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "tracking.pdf"
    )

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

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as f:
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
