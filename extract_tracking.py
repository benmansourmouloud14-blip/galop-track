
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

OUTPUT_FILE = "tracking_extracted.json"


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def extract_number(summary, horse):
    text = clean(summary)

    patterns = [
        r"(\d{1,2})\s*\(\s*\d+\s*\)\s*"
        + re.escape(horse),
        r"(\d{1,2})\s+" + re.escape(horse),
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return int(match.group(1))

    return None


def normalize_position(value):
    value = clean(value)

    if value.upper() in ("DEP", "ARR"):
        return value.upper()

    return re.sub(r"\s+", "", value)


def is_position(value):
    return bool(
        re.fullmatch(
            r"DEP|ARR|\d{3,4}\s*m",
            value,
            re.I
        )
    )


def is_time(value):
    return bool(
        re.fullmatch(
            r"\d{1,2}:\d{2}[.,]\d{2}"
            r"|\d{1,2}'\d{2}\"\d{2}"
            r"|\d{1,2}[.,]\d{2}",
            value
        )
    )


def time_to_float(value):
    value = value.strip()

    match = re.fullmatch(
        r"(\d{1,2}):(\d{2})[.,](\d{2})",
        value
    )

    if match:
        return (
            int(match.group(1)) * 60
            + int(match.group(2))
            + int(match.group(3)) / 100
        )

    match = re.fullmatch(
        r"(\d{1,2})'(\d{2})\"(\d{2})",
        value
    )

    if match:
        return (
            int(match.group(1)) * 60
            + int(match.group(2))
            + int(match.group(3)) / 100
        )

    return float(value.replace(",", "."))


def extract_segments(text):

    marker = re.search(
        r"Donn[ée]es de tracking",
        text,
        re.I
    )

    if marker:
        text = text[marker.end():]

    token_pattern = re.compile(
        r"DEP|ARR|"
        r"\d{3,4}\s*m|"
        r"\d{1,2}:\d{2}[.,]\d{2}|"
        r"\d{1,2}'\d{2}\"\d{2}|"
        r"\d{1,2}[.,]\d{2}|"
        r"\d+",
        re.I
    )

    tokens = token_pattern.findall(text)

    segments = []
    i = 0

    while i + 5 < len(tokens):

        start = tokens[i]
        end = tokens[i + 1]
        passage = tokens[i + 2]
        duration = tokens[i + 3]
        speed = tokens[i + 4]
        strides = tokens[i + 5]

        valid = (
            is_position(start)
            and is_position(end)
            and is_time(passage)
            and is_time(duration)
            and re.fullmatch(
                r"\d+(?:[,.]\d+)?",
                speed
            )
            and strides.isdigit()
        )

        if valid:

            segments.append({
                "from": normalize_position(start),
                "to": normalize_position(end),
                "passage_time": passage,
                "segment_time": duration,
                "segment_seconds": time_to_float(duration),
                "average_speed": float(
                    speed.replace(",", ".")
                ),
                "strides": int(strides)
            })

            i += 6

        else:
            i += 1

    return segments


def extract_horse_info(text):

    horse_match = re.search(
        r"Cheval\s+(.+?)\s+Jockey",
        text,
        re.I
    )

    if not horse_match:
        return None

    horse = clean(horse_match.group(1))

    jockey_match = re.search(
        r"Jockey\s+(.+?)\s+Rang d'arriv[ée]e",
        text,
        re.I
    )

    rank_match = re.search(
        r"Rang d'arriv[ée]e\s+(\d+)",
        text,
        re.I
    )

    time_match = re.search(
        r"Temps de parcours\s+(\d+:\d+\.\d+)",
        text,
        re.I
    )

    speed_match = re.search(
        r"Vitesse maximale\s+([\d,.]+)",
        text,
        re.I
    )

    fast_match = re.search(
        r"Tronçon le plus rapide\s+([\d:.'\"]+)",
        text,
        re.I
    )

    return {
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
        )
    }


def extract_tracking(pdf_path):

    results = []

    with pdfplumber.open(pdf_path) as pdf:

        pages = [
            page.extract_text() or ""
            for page in pdf.pages
        ]

        first_page = pages[0] if pages else ""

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

            info = extract_horse_info(text)

            if not info:
                continue

            horse = info["horse"]

            number = extract_number(
                first_page,
                horse
            )

            segments = extract_segments(text)

            horse_data = {
                "number": number,
                "horse": horse,
                "jockey": info["jockey"],
                "rank": info["rank"],
                "official_time": info["official_time"],
                "max_speed": info["max_speed"],
                "fastest_segment": info["fastest_segment"],
                "segments": segments,
                "source_page": page_number
            }

            results.append(horse_data)

            print("--------------------------------")
            print("PAGE:", page_number)
            print("HORSE:", horse)
            print("NUMBER:", number)
            print("SEGMENTS:", len(segments))

            for segment in segments:
                print(
                    segment["from"],
                    "->",
                    segment["to"],
                    "|",
                    segment["segment_time"],
                    "|",
                    segment["average_speed"],
                    "km/h",
                    "|",
                    segment["strides"],
                    "strides"
                )

    return {
        "race_info": race_info,
        "horses": results
    }


def main():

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

        print("ERROR: PDF not found:", pdf_path)
        sys.exit(1)

    print("Reading PDF...")

    data = extract_tracking(pdf_path)

    total_segments = sum(
        len(horse["segments"])
        for horse in data["horses"]
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("================================")
    print("EXTRACTION SUMMARY")
    print("Pages:", data["race_info"]["pages"])
    print("Horses:", len(data["horses"]))
    print("Total segments:", total_segments)

    for horse in data["horses"]:

        print(
            horse["number"],
            horse["horse"],
            "Segments:",
            len(horse["segments"])
        )

    if not data["horses"]:
        print("ERROR: No horses extracted")
        sys.exit(1)

    if total_segments == 0:
        print("ERROR: No tracking segments extracted")
        sys.exit(1)

    print("JSON saved:", OUTPUT_FILE)
    print("Extraction completed successfully.")


if __name__ == "__main__":
    main()
