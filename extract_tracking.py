MONTHS_FR_NUM = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
}


def _parse_race_date_key(date_val):
    if not date_val:
        return None
    s = str(date_val).strip()
    if not s or s == "-":
        return None

    m_iso = re.search(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", s)
    if m_iso:
        try:
            return (int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            pass

    m_dmy = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})\b", s)
    if m_dmy:
        try:
            y_raw = int(m_dmy.group(3))
            year = 2000 + y_raw if y_raw < 100 else y_raw
            return (year, int(m_dmy.group(2)), int(m_dmy.group(1)))
        except ValueError:
            pass

    m_fr = re.search(r"\b(\d{1,2})\s+([A-Za-zÀ-ÖØ-öø-ÿ]+)\s+(\d{4})\b", s)
    if m_fr:
        month = MONTHS_FR_NUM.get(m_fr.group(2).lower())
        if month:
            try:
                return (int(m_fr.group(3)), month, int(m_fr.group(1)))
            except ValueError:
                pass

    return None


def _select_latest_race_entry(races_list):
    best_entry = None
    best_sort_key = None

    for idx, entry in enumerate(races_list):
        if not isinstance(entry, dict):
            continue
        t_info = entry.get("race_info") if isinstance(entry.get("race_info"), dict) else {}
        parsed_date = _parse_race_date_key(t_info.get("date"))
        sort_key = (1 if parsed_date else 0, parsed_date or (0, 0, 0), idx)

        if best_sort_key is None or sort_key >= best_sort_key:
            best_sort_key = sort_key
            best_entry = entry

    return best_entry or {}


def load_from_tracking_extracted(tracking_path="tracking_extracted.json"):
    if not os.path.exists(tracking_path):
        return None, None

    try:
        with open(tracking_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None, None

    if not isinstance(data, dict):
        return None, None

    races_list = data.get("races")
    if not isinstance(races_list, list) or not races_list:
        return None, None

    first_race = _select_latest_race_entry(races_list)
    t_info = first_race.get("race_info") if isinstance(first_race.get("race_info"), dict) else {}
    t_horses = first_race.get("horses") if isinstance(first_race.get("horses"), list) else []

    if not t_horses:
        return None, None

    dist_val = t_info.get("distance")
    distance_str = f"{dist_val}m" if dist_val else "-"

    race_info = {
        "date": t_info.get("date") or "-",
        "track": t_info.get("track") or "-",
        "time": "-",
        "conditions": f"{t_info.get('source') or 'France Galop'} - {t_info.get('race') or '-'}",
        "distance": distance_str,
        "details": "Données de tracking France Galop (200m splits)",
    }

    mapped_races = []
    for idx, h in enumerate(t_horses, start=1):
        if not isinstance(h, dict):
            continue
        segments = h.get("segments") if isinstance(h.get("segments"), list) else []
        rank_val = h.get("rank")
        total_horses = len(t_horses)
        arr_prt = f"{rank_val}/{total_horses}" if rank_val else "-"
        ps_run_ar = _extract_t4_t5_arr(segments, rank_val)

        mapped_races.append({
            "num": str(h.get("number") or idx),
            "horse": str(h.get("horse") or "-").strip(),
            "pos_run": ps_run_ar,
            "pds": "-",
            "jockey": str(h.get("jockey") or "-").strip(),
            "jh": "-",
            "rest_days": "-",
            "arr_prt": arr_prt,
            "rank": rank_val,
            "official_time": h.get("official_time") or "-",
            "max_speed": h.get("max_speed") or "-",
            "fastest_segment": h.get("fastest_segment") or "-",
            "last_8_races": "-",
            "last_600m": _sum_last_segments(segments, 3),
            "last_400m": _sum_last_segments(segments, 2),
            "last_200m": _sum_last_segments(segments, 1),
            "positions_history": [],
            "segments": segments,
        })

    if not mapped_races:
        return None, None

    return race_info, mapped_races
