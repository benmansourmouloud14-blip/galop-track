from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader


def _clean_dash(val: Any) -> str:
    if val is None:
        return "-"
    s = re.sub(r"\s+", " ", str(val)).strip()
    if not s or s in {"-", "–", "—", "N/A", "NA", "None", "null"}:
        return "-"
    return s


def _extract_pdf_text(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    pages_text: list[str] = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            pages_text.append(txt)
    return "\n".join(pages_text)


def _detect_track(text: str) -> str:
    m = re.search(
        r"\b(CHANTILLY|CAGNES-SUR-MER|DEAUVILLE|PARISLONGCHAMP|AUTEUIL|SAINT-CLOUD|FONTAINEBLEAU|COMPIÈGNE|PAU|LYON-PARILLY|LYON LA SOIE|MARSEILLE-BORÉLY|TOULOUSE|BORDEAUX LE BOUSCAT|CLAIREFONTAINE|ARGENTAN|ANGERS|LE MANS|VICHY|CRAON|NANTES|STRASBOURG)\b",
        text,
        re.IGNORECASE,
    )
    return _clean_dash(m.group(1).upper() if m else None)


def _detect_date(text: str) -> str:
    m = re.search(
        r"\b(\d{1,2}\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4})\b",
        text,
        re.IGNORECASE,
    )
    if m:
        return _clean_dash(m.group(1))
    m2 = re.search(r"\b(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b", text)
    return _clean_dash(m2.group(1) if m2 else None)


def _extract_distance_from_section(sec_text: str) -> str:
    m = re.search(r"\bDist\.?\s*([0-9\s]{3,6})\s*m\b", sec_text, re.IGNORECASE)
    if not m:
        m = re.search(r"\b([3-5]\s?\d{3})\s*m\b", sec_text, re.IGNORECASE)
    if not m:
        return "-"
    digits = re.sub(r"\s+", "", m.group(1))
    return f"{digits}m" if digits.isdigit() else "-"


def _clean_horse_name(raw_name: str) -> str:
    s = _clean_dash(raw_name)
    if s == "-":
        return "-"
    s = re.sub(
        r"(?:\s+(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|AQ|A|SF|AA|AR|AC|AK))+$",
        "",
        s,
        flags=re.IGNORECASE,
    ).strip()
    s = re.sub(r"(?:gh|h|g|b|gr|al|n\.)$", "", s).strip()
    s = _clean_dash(s)
    if not s or re.fullmatch(r"(?:[A-Z]{1,3}\.?\s*){1,4}", s):
        return "-"
    return s


def _extract_jockey(tail: str) -> str:
    m = re.search(
        r"\b((?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*(?:\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*)?)(?=\s+(?:b\b|\d{2}(?:,\d+)?\b|~|\bh\b|\bg\b|$))",
        tail,
    )
    return _clean_dash(m.group(1)) if m else "-"


def _parse_runner_chunk(chunk: str, distance: str) -> dict[str, Any] | None:
    clean_chunk = re.sub(r"\s+", " ", chunk).strip()
    if not clean_chunk:
        return None

    if re.search(
        r"(?i)^(Propriétaires|Poulains|Pouliches|Entraîneurs|Origines|Arrivée\s*:|Mutuel\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé|Parcours\s+n°|Référence\s*:|Pour\s+tous|Seront\s+qualifiés)",
        clean_chunk,
    ):
        return None

    m = re.match(
        r"^(?:\d{1,2}\s+.+?\s+)?(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,60}?)(?=\s+(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ]|\s+\d{2}(?:,\d+)?\b|\s+~|\s*$)(.*)$",
        clean_chunk,
    )
    if not m:
        return None

    h_num = _clean_dash(m.group(1))
    if not h_num.isdigit() or not (1 <= int(h_num) <= 35):
        return None

    horse_name = _clean_horse_name(m.group(2))
    if horse_name == "-":
        return None

    tail = _clean_dash(m.group(3))
    jockey = _extract_jockey(tail)

    perf_m = re.search(r"(\d+j\s+.*)$", tail)
    last_6_races = _clean_dash(perf_m.group(1)) if perf_m else "-"

    comment_parts: list[str] = []
    if jockey != "-":
        comment_parts.append(f"J: {jockey}")
    if last_6_races != "-":
        comment_parts.append(f"Perf: {last_6_races}")
    comment = " | ".join(comment_parts) if comment_parts else "-"

    return {
        "horse_num": h_num,
        "num": h_num,
        "horse": horse_name,
        "pds": "-",
        "jockey": jockey,
        "jh": "-",
        "rest_days": "-",
        "arr_prt": "-",
        "last_6_races": last_6_races,
        "last_600m": "-",
        "last_400m": "-",
        "last_200m": "-",
        "avg_speed": "-",
        "avg_earnings": "-",
        "avg_200m_6r": "-",
        "last_race_comment": comment,
        "distance": distance,
        "positions_history": [],
        "history": [],
    }


def parse_race_from_text(raw_text: str, source_name: str) -> list[dict[str, Any]]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    track = _detect_track(joined)
    race_date = _detect_date(joined)
    reunion_m = re.search(r"\b(RÉUNION\s+\d+|R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = _clean_dash(reunion_m.group(1).upper() if reunion_m else None)
    if reunion != "-" and reunion.isdigit():
        reunion = f"R{reunion}"

    course_splits = list(re.finditer(r"(?im)^(\d{1,2}(?:re|e|ème|º)\s+Course)\b", joined))
    sections: list[tuple[str, str]] = []
    if course_splits:
        for i, match in enumerate(course_splits):
            start = match.start()
            end = course_splits[i + 1].start() if i + 1 < len(course_splits) else len(joined)
            sections.append((match.group(1).strip(), joined[start:end]))
    else:
        sections.append((Path(source_name).stem.upper(), joined))

    races_out: list[dict[str, Any]] = []
    for sec_label, sec_text in sections:
        sec_lines = [ln.strip() for ln in sec_text.splitlines() if ln.strip()]

        prix_m = re.search(
            r"(?im)^\d{1,2}(?:re|e|ème|º)\s+Course\s+(PRIX\s+[A-ZÀ-ÖØ-öø-ÿ0-9'’\-\s]{2,50}?)(?=\s*(?:\n|Opérations:|$))",
            sec_text,
        )
        prix_title = _clean_dash(prix_m.group(1) if prix_m else None)
        race_code = (
            f"{_clean_dash(sec_label)} {prix_title}".strip()
            if prix_title != "-"
            else _clean_dash(sec_label)
        )

        distance = _extract_distance_from_section(sec_text)

        grouped_chunks: list[str] = []
        for ln in sec_lines:
            if re.match(r"^\d{1,2}\s+.+?\s+\d{1,2}\s+[A-ZÀ-ÖØ-öø-ÿ]", ln):
                grouped_chunks.append(ln)
            elif grouped_chunks and not re.search(
                r"(?i)^(Propriétaires|Poulains|Pouliches|Entraîneurs|Origines|Arrivée\s*:|Mutuel\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé|\d{1,2}(?:re|e|ème|º)\s+Course)",
                ln,
            ):
                grouped_chunks[-1] = f"{grouped_chunks[-1]} {ln}"
            else:
                grouped_chunks.append(ln)

        horses: list[dict[str, Any]] = []
        seen_nums: set[str] = set()
        for ch in grouped_chunks:
            runner = _parse_runner_chunk(ch, distance)
            if runner and runner["num"] not in seen_nums:
                seen_nums.add(runner["num"])
                horses.append(runner)

        races_out.append(
            {
                "track": track,
                "reunion": reunion,
                "race_code": race_code,
                "date": race_date,
                "distance": distance,
                "source_pdf": source_name,
                "horses": horses,
            }
        )

    return races_out


def _race_key(race: dict[str, Any]) -> tuple[str, str, str]:
    return (
        _clean_dash(race.get("date")).lower(),
        _clean_dash(race.get("track")).lower(),
        _clean_dash(race.get("race_code")).lower(),
    )


def merge_races(existing: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in existing:
        by_key[_race_key(r)] = r
    for r in incoming:
        by_key[_race_key(r)] = r
    return list(by_key.values())


def main() -> None:
    pdf_dir = Path("Pdf_input")
    out_path = Path("races.json")

    existing: list[dict[str, Any]] = []
    if out_path.exists():
        try:
            loaded = json.loads(out_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = loaded
            elif isinstance(loaded, dict) and isinstance(loaded.get("races"), list):
                existing = loaded["races"]
        except Exception:
            existing = []

    incoming: list[dict[str, Any]] = []
    if pdf_dir.exists():
        for pdf_file in sorted(pdf_dir.glob("*.pdf")):
            raw_text = _extract_pdf_text(pdf_file)
            incoming.extend(parse_race_from_text(raw_text, pdf_file.name))

    merged = merge_races(existing, incoming)
    out_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
