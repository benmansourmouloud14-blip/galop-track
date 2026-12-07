import json
import re
from pathlib import Path
from pypdf import PdfReader

CANDIDATE_DIRS = [Path("Pdf_input"), Path("pdf_input"), Path("PDF_INPUT")]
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
            horses.append({
                "horse_num": clean_or_dash(m_horse.group(1)),
                "horse": clean_or_dash(m_horse.group(2)),
                "avg_speed": "-",
                "avg_earnings": "-",
                "avg_200m_6r": "-",
                "last_200m": "-",
                "last_race_comment": "-",
                "distance": distance,
                "history": []
            })

    return {
        "track": track,
        "reunion": reunion,
        "race_code": race_code,
        "date": race_date,
        "distance": distance,
        "source_pdf": pdf_path.name,
        "horses": horses
    }


def main():
    input_dir = find_input_dir()
    pdf_files = sorted(
        [p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"],
        key=lambda p: p.name.lower()
    )

    races = []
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
                "horses": []
            })

    payload = {"races": races}
    OUTPUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Dir={input_dir} | PDFs={len(pdf_files)} | Generated {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
