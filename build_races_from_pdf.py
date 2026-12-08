import json
import re
from pathlib import Path
from pypdf import PdfReader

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
    return "-" if not s or s in {"-.", "--", "–"} else s


def _norm_horse_name(name: str) -> str:
    s = _clean_dash(name).upper()
    s = re.sub(r"\((?:AQ|FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|A|SF|AA|AR|AC|AK)\)", "", s)
    s = re.sub(r"\b(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN)\b", "", s)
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


def _split_time_to_cs(t_str: str) -> int | None:
    m = re.fullmatch(r"(\d{2}):(\d{2})\.(\d{2})", t_str.strip())
    if not m:
        return None
    mins = int(m.group(1))
    secs = int(m.group(2))
    cs = int(m.group(3))
    return ((mins * 60 + secs) * 100) + cs


def _format_cs_to_time(total_cs: int) -> str:
    mins = total_cs // 6000
    rem = total_cs % 6000
    secs = rem // 100
    cs = rem % 100
    return f"{mins:02d}:{secs:02d}.{cs:02d}"


def _sum_last_splits(splits: list[str], count: int) -> str:
    if len(splits) < count:
        return "-"
    total_cs = 0
    for sp in splits[-count:]:
        val = _split_time_to_cs(sp)
        if val is None:
            return "-"
        total_cs += val
    return _format_cs_to_time(total_cs)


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


def _extract_distance_from_section(sec_text: str) -> str:
    m_dist = re.search(r"\bDist\.?\s*(\d[\d\s]{2,5})\s*m\b", sec_text, re.IGNORECASE)
    if m_dist:
        digits = re.sub(r"\s+", "", m_dist.group(1))
        if digits.isdigit() and 800 <= int(digits) <= 6000:
            return f"{int(digits)}m"

    m_alt = re.search(r"\b([1-5]\s?\d{3})\s*m\b", sec_text, re.IGNORECASE)
    if m_alt:
        digits = re.sub(r"\s+", "", m_alt.group(1))
        if digits.isdigit() and 800 <= int(digits) <= 6000:
            return f"{int(digits)}m"

    return "-"


def _is_tracking_text(text: str) -> bool:
    return bool(
        re.search(
            r"(?m)^[A-Z0-9' -]{2,35}\n(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\- ]{1,25}\n\d{1,2}\s+\d{2},\d{2}",
            text,
        )
        or re.search(r"(?m)^T\d+\s*\n\s*\d{2}:\d{2}\.\d{2}", text)
    )


def parse_tracking_blocks(raw_text: str, source_name: str) -> dict[str, list[dict]]:
    """
    يستخرج كتل التتبع مثل:
    8
    (6)
    KIEVSKY
    E. HARDOUIN
    1 64,51
    ...
    00:11.76
    1'57"41
    """
    track = _detect_track(raw_text)
    race_date = _detect_date(raw_text)
    dist_m = re.search(r"\b(\d{3,4})\s*m\b", raw_text, re.IGNORECASE)
    distance = _clean_dash(f"{dist_m.group(1)}m" if dist_m else None)

    found: dict[str, list[dict]] = {}
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]

    i = 0
    while i < len(lines) - 2:
        if re.fullmatch(r"\d{1,2}", lines[i]):
            h_num = lines[i]
            j_idx = i + 1
            if j_idx < len(lines) and re.fullmatch(r"\(\d{1,2}\)", lines[j_idx]):
                j_idx += 1

            if j_idx + 2 < len(lines):
                horse_cand = lines[j_idx]
                jockey_cand = lines[j_idx + 1]
                speed_line = lines[j_idx + 2]

                m_spd = re.match(r"^(\d{1,2})\s+(\d{2},\d{2})$", speed_line)
                if m_spd and re.fullmatch(r"[A-Z0-9' -]{2,35}", horse_cand):
                    nk = _norm_horse_name(horse_cand)
                    rank_val = _clean_dash(m_spd.group(1))
                    speed_val = _clean_dash(m_spd.group(2))
                    jockey_val = _clean_dash(jockey_cand)

                    # جمع مقاطع الأزمنة داخل كتلة هذا الحصان حتى بداية حصان آخر أو نهاية النص
                    k = j_idx + 3
                    split_times: list[str] = []
                    while k < len(lines):
                        if (
                            k + 3 < len(lines)
                            and re.fullmatch(r"\d{1,2}", lines[k])
                            and re.fullmatch(r"[A-Z0-9' -]{2,35}", lines[k + 2] if not re.fullmatch(r"\(\d{1,2}\)", lines[k + 1]) else lines[k + 2])
                        ):
                            break
                        if re.fullmatch(r"\d{2}:\d{2}\.\d{2}", lines[k]):
                            split_times.append(lines[k])
                        k += 1

                    # في هذا النسق يظهر بعد كل مقطع (زمن مقطع) ثم (زمن تراكمي)؛ نلتقط أزمنة المقاطع الفردية إن أمكن
                    individual_splits: list[str] = []
                    for idx_t, t_val in enumerate(split_times):
                        if idx_t == 0:
                            individual_splits.append(t_val)
                        elif idx_t % 2 == 1:
                            individual_splits.append(t_val)

                    last_200m = _clean_dash(individual_splits[-1] if individual_splits else None)
                    last_600m = _sum_last_splits(individual_splits, 3)

                    found.setdefault(nk, []).append({
                        "date": race_date,
                        "track": track,
                        "distance": distance,
                        "jockey": jockey_val,
                        "pos_run": rank_val,
                        "last_600m": last_600m,
                        "last_200m": last_200m,
                        "post_arr": "-",
                        "speed": speed_val,
                        "earnings": "-",
                        "source_pdf": source_name,
                        "horse_num": h_num,
                    })
                    i = k
                    continue
        i += 1

    return found


def _parse_runner_line(line: str, distance: str) -> dict | None:
    m = re.match(
        r"^(\d{1,2})\s+(.+?)\s+(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,45}?)\s+"
        r"((?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-\s]{1,25}?)\s+"
        r"(\d+(?:,\d+)?)\b(.*)$",
        line,
    )
    if not m:
        return None

    h_num = _clean_dash(m.group(3))
    num_int = int(h_num) if h_num.isdigit() else -1
    if num_int < 1 or num_int > 30:
        return None

    raw_horse_block = _clean_dash(m.group(4))
    if raw_horse_block == "-":
        return None

    horse_name = re.sub(
        r"(?:\s+(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|AQ|A|SF|AA|AR|AC|AK))+$",
        "",
        raw_horse_block,
        flags=re.IGNORECASE,
    ).strip()
    horse_name = _clean_dash(horse_name)

    if horse_name == "-" or re.fullmatch(r"(?:[A-Z]{1,3}\.?\s*){1,4}", horse_name):
        return None

    jockey = _clean_dash(m.group(5))
    tail = m.group(6).strip()

    perf_match = re.search(r"(\d+j\s+.*)$", tail)
    last_6_races = _clean_dash(perf_match.group(1) if perf_match else None)
    comment = (
        f"J: {jockey} | Perf: {last_6_races}"
        if (jockey != "-" and last_6_races != "-")
        else (f"J: {jockey}" if jockey != "-" else (f"Perf: {last_6_races}" if last_6_races != "-" else "-"))
    )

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


def parse_race_from_text(raw_text: str, source_name: str) -> list[dict]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    track = _detect_track(joined)
    race_date = _detect_date(joined)
    reunion_m = re.search(r"\b(RÉUNION\s+\d+|R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = "R3" if (reunion_m and "3" in reunion_m.group(1)) else (
        _clean_dash(re.search(r"\b\d+\b", reunion_m.group(1)).group(0)) if reunion_m else "-"
    )
    if reunion != "-" and not reunion.startswith("R"):
        reunion = f"R{reunion}"

    course_splits = list(re.finditer(r"(?im)^(\d{1,2}(?:re|e|ème|º)\s+Course)\b", joined))
    sections = []
    if course_splits:
        for i, match in enumerate(course_splits):
            start = match.start()
            end = course_splits[i + 1].start() if i + 1 < len(course_splits) else len(joined)
            sections.append((match.group(1).strip(), joined[start:end]))
    else:
        sections.append((Path(source_name).stem.upper(), joined))

    races_out = []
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

        horses = []
        seen_nums = set()

        for ln in sec_lines:
            if re.search(
                r"(?i)^(Propriétaires|Entraîneurs|Origines|Arrivée\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé)",
                ln,
            ):
                continue

            runner = _parse_runner_line(ln, distance)
            if runner and runner["num"] not in seen_nums:
                seen_nums.add(runner["num"])
                horses.append(runner)

        races_out.append({
            "track": track,
            "reunion": reunion,
            "race_code": race_code,
            "date": race_date,
            "distance": distance,
            "source_pdf": source_name,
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
        if _is_tracking_text(raw_text):
            found = parse_tracking_blocks(raw_text, pdf_path.name)
            for nk, recs in found.items():
                tracking_records.setdefault(nk, []).extend(recs)
        else:
            incoming_races.extend(parse_race_from_text(raw_text, pdf_path.name))

    existing_races = load_existing_races(OUTPUT_JSON)
    merged = merge_races(existing_races, incoming_races)
    final_races = attach_history_up_to_8(merged, extra_records=tracking_records)

    OUTPUT_JSON.write_text(
        json.dumps(final_races, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
