import json
import re
from pathlib import Path
from pypdf import PdfReader

# يدعم Pdf_input أولاً ويلتقط أي ملفات pdf إن وُجدت
PDF_DIR = Path("Pdf_input") if Path("Pdf_input").exists() else Path("pdf_input")
OUTPUT_JSON = Path("races.json")

_MONTHS_FR = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3,
    "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "août": 8, "aout": 8, "septembre": 9, "octobre": 10,
    "novembre": 11, "décembre": 12, "decembre": 12,
}

KNOWN_TRACKS = [
    "PARISLONGCHAMP", "CHANTILLY", "SAINT-CLOUD", "DEAUVILLE", "FONTAINEBLEAU",
    "MAISON-LAFFITTE", "COMPIEGNE", "COMPIÈGNE", "LYON-PARILLY", "LYON LA SOIE",
    "TOULOUSE", "BORDEAUX", "MARSEILLE-BORELY", "CAGNES-SUR-MER", "ANGERS",
    "NANTES", "STRASBOURG", "VICHY", "CLAIREFONTAINE", "ARGENTAN",
    "KHEMISSET", "ANFA", "MEKNES", "SETTAT",
]


def _clean_dash(val) -> str:
    if val is None:
        return "-"
    s = re.sub(r"\s+", " ", str(val)).strip()
    return "-" if not s or s in {"-.", "--"} else s


def _norm_horse_name(name: str) -> str:
    s = _clean_dash(name).upper()
    s = re.sub(r"\((?:AQ|FR|IRE|GB|GER|USA|ITY|SPA)\)", "", s)
    s = re.sub(r"\b(?:FR|IRE|GB|GER|USA|ITY|SPA)\b", "", s)
    s = re.sub(r"[^A-Z0-9\s'-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _parse_date_tuple(date_str: str) -> tuple[int, int, int] | None:
    s = _clean_dash(date_str)
    if s == "-":
        return None

    m_iso = re.search(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", s)
    if m_iso:
        y, mo, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return (y, mo, d)

    m_dmy = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})\b", s)
    if m_dmy:
        d, mo, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if y < 100:
            y += 2000
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return (y, mo, d)

    m_fr = re.search(r"\b(\d{1,2})\s+([A-Za-zÀ-ÖØ-öø-ÿ]+)\s+(\d{4})\b", s, re.IGNORECASE)
    if m_fr:
        d = int(m_fr.group(1))
        mo = _MONTHS_FR.get(m_fr.group(2).lower())
        y = int(m_fr.group(3))
        if mo and 1 <= d <= 31:
            return (y, mo, d)

    return None


def _sort_key_desc(date_str: str, fallback_idx: int) -> tuple[int, tuple[int, int, int], int]:
    parsed = _parse_date_tuple(date_str)
    if parsed is not None:
        return (1, parsed, -fallback_idx)
    return (0, (0, 0, 0), -fallback_idx)


def extract_text_from_pdf(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _detect_track(text: str) -> str:
    upper = text.upper()
    for tr in KNOWN_TRACKS:
        if re.search(rf"\b{re.escape(tr)}\b", upper):
            return tr.replace("COMPIÈGNE", "COMPIEGNE")
    return "-"


def _detect_date(text: str) -> str:
    m = re.search(
        r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ]+\s+\d{4})\b",
        text,
        re.IGNORECASE,
    )
    return _clean_dash(m.group(1) if m else None)


def _is_tracking_pdf(text: str) -> bool:
    return bool(
        re.search(
            r"(?i)\b(Statistiques Tracking|Données de tracking|Derniers 600m|Vitesse maximale|Vitesse moyenne|Rang d'arrivée)\b",
            text,
        )
    )


def parse_tracking_pdf(text: str, source_name: str) -> dict[str, list[dict]]:
    track = _detect_track(text)
    race_date = _detect_date(text)
    dist_m = re.search(r"\b(\d{3,4})\s*m\b", text, re.IGNORECASE)
    distance = _clean_dash(f"{dist_m.group(1)}m" if dist_m else None)

    part_nums = re.findall(r"(?m)^\s*(\d{1,2})\s*\n\s*\(\d{1,2}\)", text)
    total_runners = str(len(set(part_nums))) if part_nums else "-"

    found: dict[str, list[dict]] = {}
    blocks = re.split(r"(?m)(?=Cheval\s*\n\s*\|\s*[A-Z0-9' -]+)", text)

    for blk in blocks[1:]:
        h_m = re.search(r"Cheval\s*\n\s*\|\s*([A-Z0-9' -]+)", blk)
        if not h_m:
            continue
        horse_name = _clean_dash(h_m.group(1))
        nk = _norm_horse_name(horse_name)
        if not nk or nk == "-":
            continue

        jock_m = re.search(r"Jockey\s*\n\s*\|\s*([^\n]+)", blk)
        jockey = _clean_dash(jock_m.group(1) if jock_m else None)

        rang_m = re.search(r"Rang d'arrivée\s*\n\s*\|\s*(\d{1,2})", blk)
        rang = _clean_dash(rang_m.group(1) if rang_m else None)
        pos_run = f"{rang}/{total_runners}" if (rang != "-" and total_runners != "-") else rang

        vmax_m = re.search(r"Vitesse maximale\s*\n\s*\|\s*(?:\([^\n]+\)\s*\n\s*)?(\d+(?:,\d+)?)", blk)
        v_max = _clean_dash(vmax_m.group(1) if vmax_m else None)

        avg_m = re.search(r"Vitesse moyenne\s*\n\s*\|\s*(\d+(?:,\d+)?)", blk)
        avg_spd = _clean_dash(avg_m.group(1) if avg_m else None)
        speed = v_max if v_max != "-" else avg_spd

        times_all = re.findall(r"\b\d{2}:\d{2}\.\d{2}\b", blk)
        last_200m = _clean_dash(times_all[-2] if len(times_all) >= 2 else None)
        post_arr = _clean_dash(times_all[-1] if len(times_all) >= 1 else None)

        found.setdefault(nk, []).append({
            "date": race_date,
            "track": track,
            "distance": distance,
            "jockey": jockey,
            "pos_run": pos_run,
            "last_600m": "-",
            "last_200m": last_200m,
            "post_arr": post_arr,
            "speed": speed,
            "earnings": "-",
            "source_pdf": source_name,
        })

    return found


def _extract_jockey_from_line(line: str, horse_name: str) -> str:
    idx = line.find(horse_name)
    if idx == -1:
        return "-"
    tail = line[idx + len(horse_name):].strip()
    m = re.match(
        r"^[\|\s\)\(Þ\*\~]*((?:Mme\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s*[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]{1,25})",
        tail,
    )
    if m:
        cand = _clean_dash(m.group(1))
        if not re.fullmatch(r"\d+(?:,\d+)?\s*(?:kg|m)?", cand, re.IGNORECASE):
            return cand
    return "-"


def parse_race_from_pdf(pdf_path: Path, raw_text: str) -> list[dict]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    track = _detect_track(joined)
    race_date = _detect_date(joined)
    reunion_m = re.search(r"\b(R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = _clean_dash(reunion_m.group(1).upper() if reunion_m else "R1")

    course_splits = list(re.finditer(r"(?im)^(\d{1,2}(?:re|e|ème|º)\s+Course)\b", joined))
    sections = []
    if course_splits:
        for i, match in enumerate(course_splits):
            start = match.start()
            end = course_splits[i + 1].start() if i + 1 < len(course_splits) else len(joined)
            sections.append((match.group(1).strip(), joined[start:end]))
    else:
        sections.append((pdf_path.stem.upper(), joined))

    races_out = []
    for sec_label, sec_text in sections:
        sec_lines = [ln.strip() for ln in sec_text.splitlines() if ln.strip()]
        prix_m = re.search(
            r"(?im)\b(PRIX\s+[A-ZÀ-ÖØ-öø-ÿ0-9'\-\s]{2,45}?)(?=\s*(?:\(|Steeple|Haies|Plat|Dist\.|\n|$))",
            sec_text,
        )
        prix_title = _clean_dash(prix_m.group(1) if prix_m else None)
        race_code = (
            f"{_clean_dash(sec_label)} {prix_title}".strip()
            if prix_title != "-"
            else _clean_dash(sec_label)
        )

        dist_m = re.search(r"\b(\d{3,4})\s*m\b", sec_text, re.IGNORECASE)
        distance = _clean_dash(f"{dist_m.group(1)}m" if dist_m else None)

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

            h_num = _clean_dash(m_horse.group(1))
            raw_horse = re.sub(r"[Þ\*~]+$", "", m_horse.group(2).strip()).strip()
            if re.fullmatch(r"(?:COURSE|PARTANTS|PRIX|EUROS|MÈTRES|METRES)", raw_horse, re.IGNORECASE):
                continue

            h_name = _clean_dash(raw_horse)
            num_int = int(h_num) if h_num.isdigit() else -1
            if num_int < 1 or num_int > 30 or h_name == "-" or h_num in seen_nums:
                continue

            seen_nums.add(h_num)
            jockey = _extract_jockey_from_line(ln, raw_horse)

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

        races_out.append({
            "track": track,
            "reunion": reunion,
            "race_code": race_code,
            "date": race_date,
            "distance": distance,
            "source_pdf": pdf_path.name,
            "horses": horses,
        })

    return races_out


def attach_history_up_to_8(races: list[dict], extra_records: dict[str, list[dict]] | None = None) -> list[dict]:
    pool_by_horse: dict[str, list[tuple[tuple[int, tuple[int, int, int], int], dict]]] = {}
    seq_counter = 0

    def add_record(horse_key: str, rec: dict):
        nonlocal seq_counter
        seq_counter += 1
        d_val = _clean_dash(rec.get("date"))
        clean_rec = {
            "date": d_val,
            "track": _clean_dash(rec.get("track")),
            "distance": _clean_dash(rec.get("distance")),
            "jockey": _clean_dash(rec.get("jockey")),
            "pos_run": _clean_dash(rec.get("pos_run") or rec.get("pos_runners")),
            "last_600m": _clean_dash(rec.get("last_600m")),
            "last_200m": _clean_dash(rec.get("last_200m")),
            "post_arr": _clean_dash(rec.get("post_arr")),
            "speed": _clean_dash(rec.get("speed") or rec.get("v_max")),
            "earnings": _clean_dash(rec.get("earnings")),
        }
        pool_by_horse.setdefault(horse_key, []).append((_sort_key_desc(d_val, seq_counter), clean_rec))

    if isinstance(extra_records, dict):
        for k, recs in extra_records.items():
            nk = _norm_horse_name(k)
            if nk and isinstance(recs, list):
                for rec in recs:
                    if isinstance(rec, dict):
                        add_record(nk, rec)

    for r in races:
        r_date = _clean_dash(r.get("date"))
        r_track = _clean_dash(r.get("track"))
        r_dist = _clean_dash(r.get("distance"))
        r_horses = r.get("horses") if isinstance(r.get("horses"), list) else []
        r_total = len(r_horses) if r_horses else None

        for h in r_horses:
            h_name = _clean_dash(h.get("horse") or h.get("cheval") or h.get("name"))
            nk = _norm_horse_name(h_name)
            if not nk or nk == "-":
                continue

            existing_hist = h.get("history") if isinstance(h.get("history"), list) else []
            for item in existing_hist:
                if isinstance(item, dict):
                    add_record(nk, item)

            rank_raw = _clean_dash(h.get("rank"))
            pos_run = f"{rank_raw}/{r_total}" if rank_raw != "-" and r_total else rank_raw
            jock = _clean_dash(h.get("jockey"))
            l600 = _clean_dash(h.get("last_600m"))
            l200 = _clean_dash(h.get("last_200m"))
            p_arr = _clean_dash(h.get("post_arr"))
            spd = _clean_dash(h.get("max_speed") or h.get("avg_speed") or h.get("speed"))
            earn = _clean_dash(h.get("avg_earnings") or h.get("earnings"))

            if any(x != "-" for x in (l600, l200, p_arr, spd, earn, pos_run)):
                add_record(nk, {
                    "date": r_date,
                    "track": r_track,
                    "distance": r_dist,
                    "jockey": jock,
                    "pos_run": pos_run,
                    "last_600m": l600,
                    "last_200m": l200,
                    "post_arr": p_arr,
                    "speed": spd,
                    "earnings": earn,
                })

    sorted_history_map: dict[str, list[dict]] = {}
    for nk, items in pool_by_horse.items():
        items.sort(key=lambda pair: pair[0], reverse=True)
        sorted_history_map[nk] = [pair[1] for pair in items[:8]]

    for r in races:
        for h in r.get("horses", []):
            h_name = _clean_dash(h.get("horse") or h.get("cheval") or h.get("name"))
            nk = _norm_horse_name(h_name)
            hist8 = sorted_history_map.get(nk, [])[:8]
            h["history"] = hist8
            if hist8:
                h["last_600m"] = _clean_dash(
                    h.get("last_600m") if _clean_dash(h.get("last_600m")) != "-" else hist8[0].get("last_600m")
                )
                h["last_200m"] = _clean_dash(
                    h.get("last_200m") if _clean_dash(h.get("last_200m")) != "-" else hist8[0].get("last_200m")
                )
                h["avg_speed"] = _clean_dash(
                    h.get("avg_speed") if _clean_dash(h.get("avg_speed")) != "-" else hist8[0].get("speed")
                )

    ordered_races = [
        pair[1]
        for pair in sorted(
            enumerate(races),
            key=lambda idx_r: _sort_key_desc(_clean_dash(idx_r[1].get("date")), idx_r[0]),
            reverse=True,
        )
    ]
    return ordered_races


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
        return f"{_clean_dash(r.get('date'))}|{_clean_dash(r.get('track'))}|{_clean_dash(r.get('race_code'))}"

    for r in existing:
        merged_map[race_key(r)] = r
    for r in incoming:
        merged_map[race_key(r)] = r

    return list(merged_map.values())


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    incoming_races: list[dict] = []
    tracking_records: dict[str, list[dict]] = {}

    for pdf_path in sorted(PDF_DIR.glob("*.pdf")):
        raw_text = extract_text_from_pdf(pdf_path)
        if _is_tracking_pdf(raw_text):
            found = parse_tracking_pdf(raw_text, pdf_path.name)
            for nk, recs in found.items():
                tracking_records.setdefault(nk, []).extend(recs)
        else:
            incoming_races.extend(parse_race_from_pdf(pdf_path, raw_text))

    existing_races = load_existing_races(OUTPUT_JSON)
    merged = merge_races(existing_races, incoming_races)
    final_races = attach_history_up_to_8(merged, extra_records=tracking_records)

    OUTPUT_JSON.write_text(
        json.dumps(final_races, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
