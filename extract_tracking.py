
import re
import json
import sys
import urllib.request
from pathlib import Path

import pdfplumber

PDF_URL = (
    "https://www7.france-galop.com/"
    "Casaques/Tracking/"
    "20261205CHA01_last_times_fr.pdf"
)


def clean(value):
    return re.sub(r"\s+", " ", value).strip()


def get_race_number(summary, horse):
    text = clean(summary)

    match = re.search(
        re.escape(horse),
        text,
        re.IGNORECASE
    )

    if not match:
        return None

    before = text[:match.start()]

    number_match = re.search(
        r"(\d{1,2})\s*\(\s*\d+\s*\)\s*$",
        before
    )

    if number_match:
        return int(number_match.group(1))

    return None


def extract_segments(text):

    marker = re.search(
        r"Données de tracking",
        text,
        re.IGNORECASE
    )

    if not marker:
        return []

    section = text[marker.end():]

    tokens = re.findall(
        r"DEP|ARR|"
        r"\d{3,4}m|"
        r"\d{2}:\d{2}\.\d{2}|"
        r"\d+(?:[,.]\d+)?",
        section,
        re.IGNORECASE
    )

    segments = []
    i = 0

    def valid_position(value):
        return (
            value in ("DEP", "ARR")
            or re.fullmatch(r"\d{3,4}m", value)
            is not None
        )

    def valid_time(value):
        return (
            re.fullmatch(
                r"\d{2}:\d{2}\.\d{2}",
                value
            ) is not None
        )

    while i + 5 < len(tokens):

        start = tokens[i]
        end = tokens[i + 1]
        cumulative = tokens[i + 2]
        duration = tokens[i + 3]
        speed = tokens[i + 4]
        strides = tokens[i + 5]

        valid = (
            valid_position(start)
            and valid_position(end)
            and valid_time(cumulative)
            and valid_time(duration)
            and re.fullmatch(
                r"\d+(?:[,.]\d+)?",
                speed
            )
            and strides.isdigit()
        )

        if valid:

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

    horses = []

    with pdfplumber.open(pdf_path) as pdf:

        pages = [
            page.extract_text() or ""
            for page in pdf.pages
        ]

        summary = pages[0]

        race_match = re.search(
            r"(C\d+)\s*-\s*(.*?)\s*-\s*(\d+)m",
            summary
        )

        track_match = re.search(
            r"Statistiques Tracking\s+([A-ZÀ-Ÿ ]+)",
            summary
        )

        date_match = re.search(
            r"(\d{1,2} \w+ \d{4})",
            summary
        )

        race_info = {
            "source": "France Galop",
            "pdf": Path(pdf_path).name,
            "pages": len(pdf.pages),
            "track": (
                clean(track_match.group(1))
                if track_match else None
            ),
            "date": (
                date_match.group(1)
                if date_match else None
            ),
            "race": (
                race_match.group(1)
                if race_match else None
            ),
            "conditions": (
                clean(race_match.group(2))
                if race_match else None
            ),
            "distance": (
                int(race_match.group(3))
                if race_match else None
            )
        }

        for page_number, text in enumerate(
            pages[1:],
            start=2
        ):

            horse_match = re.search(
                r"Cheval\s+(.+?)\s+Jockey",
                text,
                re.IGNORECASE
            )

            if not horse_match:
                continue

            horse = clean(horse_match.group(1))

            jockey_match = re.search(
                r"Jockey\s+(.+?)\s+Rang d'arrivée",
                text,
                re.IGNORECASE
            )

            rank_match = re.search(
                r"Rang d'arrivée\s+(\d+)",
                text,
                re.IGNORECASE
            )

            time_match = re.search(
                r"Temps de parcours\s+(\d{2}:\d{2}\.\d{2})",
                text,
                re.IGNORECASE
            )

            speed_match = re.search(
                r"Vitesse maximale\s+([\d,]+)",
                text,
                re.IGNORECASE
            )

            segments = extract_segments(text)

            horses.append({

                "number": get_race_number(
                    summary,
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

                "segments": segments,

                "segments_count": len(segments),

                "source_page": page_number
            })

    return {
        "race_info": race_info,
        "horses": horses
    }


if __name__ == "__main__":

    pdf_path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "tracking.pdf"
    )

    if pdf_path == "--download":

        pdf_path = "tracking.pdf"

        print("Downloading France Galop PDF...")

        urllib.request.urlretrieve(
            PDF_URL,
            pdf_path
        )

    if not Path(pdf_path).exists():

        print("ERROR: PDF not found")
        sys.exit(1)

    data = extract_tracking(pdf_path)

    total_segments = sum(
        len(h["segments"])
        for h in data["horses"]
    )

    print("Pages:", data["race_info"]["pages"])
    print("Horses:", len(data["horses"]))
    print("Total segments:", total_segments)

    for horse in data["horses"]:

        print(
            horse["number"],
            horse["horse"],
            "Segments:",
            horse["segments_count"]
        )

    if total_segments == 0:

        print("ERROR: No tracking segments extracted")
        sys.exit(1)

    with open(
        "tracking_extracted.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("Extraction completed successfully")
