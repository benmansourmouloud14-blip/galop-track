import json
import re
from datetime import datetime, timezone


def parse_time_to_seconds(time_str):
    if not time_str:
        return None
    s = str(time_str).strip()

    m_min_sec = re.search(r"(\d+)\s*'\s*(\d+)\s*\"(\d+)", s)
    if m_min_sec:
        mins = int(m_min_sec.group(1))
        secs = int(m_min_sec.group(2))
        hundredths = int(m_min_sec.group(3))
        return mins * 60 + secs + hundredths / 100.0

    m_sec = re.search(r"(\d+)\s*\"(\d+)", s)
    if m_sec:
        secs = int(m_sec.group(1))
        hundredths = int(m_sec.group(2))
        return secs + hundredths / 100.0

    m_num = re.search(r"(\d+(?:\.\d+)?)", s)
    if m_num:
        return float(m_num.group(1))

    return None


def clean_independent_time(val):
    if not val:
        return "-"
    s = str(val).strip()
    s = re.sub(r"^\s*\d+\s*-\s*/\s*", "", s)
    return s.strip() or "-"


def rank_stage_fastest_to_slowest(races, raw_key, out_key):
    entries = []
    for idx, r in enumerate(races):
        raw_val = clean_independent_time(r.get(raw_key, ""))
        r[raw_key] = raw_val
        sec = parse_time_to_seconds(raw_val)
        entries.append((idx, raw_val, sec))

    valid_entries = [e for e in entries if e[2] is not None]
    valid_entries.sort(key=lambda item: item[2])

    total_valid = len(valid_entries)
    rank_map = {}

    for pos_idx, (orig_idx, raw_val, sec) in enumerate(valid_entries, start=1):
        if pos_idx == 1:
            arrow = "⚡"
            tier = "FAST"
        elif pos_idx <= max(2, (total_valid + 1) // 2):
            arrow = "▲"
            tier = "MID-FAST"
        elif pos_idx < total_valid:
            arrow = "●"
            tier = "MID"
        else:
            arrow = "▼"
            tier = "SLOW"

        rank_map[orig_idx] = {
            "time_text": raw_val or "-",
            "seconds": sec,
            "rank": pos_idx,
            "total": total_valid,
            "arrow": arrow,
            "tier": tier,
            "badge": f"{arrow} #{pos_idx}/{total_valid}",
        }

    for idx, r in enumerate(races):
        raw_val = str(r.get(raw_key, "")).strip() or "-"
        r[out_key] = rank_map.get(
            idx,
            {
                "time_text": raw_val,
                "seconds": None,
                "rank": None,
                "total": total_valid,
                "arrow": "•",
                "tier": "NONE",
                "badge": "-",
            },
        )


def normalize_history(history):
    if not history:
        return []
    return [str(item).strip() for item in history[:5] if str(item).strip()]


def format_horse_number(race, index):
    raw_num = str(race.get("num", "")).strip() or str(index)
    digits = re.sub(r"[^\d]", "", raw_num) or str(index)
    return f"#{digits}"


def main():
    now_iso = datetime.now(timezone.utc).isoformat()

    race_info = {
        "date": "05/12/2026",
        "track": "CHANTILLY",
        "time": "14:15",
        "conditions": "Plat - 3 ans et plus - Classe 2 - PSF - Corde à droite",
        "distance": "1200m / PSF",
        "details": "5 partants testés • Classement 600M / 400M / 200M (Rapide → Lent)",
    }

    raw_races = [
        {
            "num": "1",
            "date_time": "05/12/2026 14:15",
            "track": "CHANTILLY",
            "dis_psf": "1200/PSF",
            "horse": "AL BARQ",
            "pds": "58.0",
            "jockey": "Barzalona",
            "jh": "2",
            "rest_days": "19j",
            "arr_prt": "1/14",
            "last_8_races": "1/14 2/12 4/10 1/11 3/13 2/9 5/14 1/8",
            "last_600m": '35"10',
            "last_400m": '23"55',
            "last_200m": '11\'48"20',
            "positions_history": [
                "600m:4 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:5 -> 400m:3 -> 200m:2 -> Fin:2",
                "600m:8 -> 400m:6 -> 200m:5 -> Fin:4",
                "600m:3 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:3",
            ],
        },
        {
            "num": "2",
            "date_time": "05/12/2026 14:50",
            "track": "DEAUVILLE",
            "dis_psf": "1600/PSF",
            "horse": "RIH AL-SAHRA",
            "pds": "56.5",
            "jockey": "Soumillon",
            "jh": "1",
            "rest_days": "24j",
            "arr_prt": "3/13",
            "last_8_races": "3/13 1/12 2/11 5/9 2/14 4/10 1/8 3/12",
            "last_600m": '36"05',
            "last_400m": '22"95',
            "last_200m": '11\'31"60',
            "positions_history": [
                "600m:7 -> 400m:5 -> 200m:3 -> Fin:3",
                "600m:4 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:6 -> 400m:3 -> 200m:2 -> Fin:2",
                "600m:9 -> 400m:7 -> 200m:6 -> Fin:5",
                "600m:5 -> 400m:4 -> 200m:2 -> Fin:2",
            ],
        },
        {
            "num": "3",
            "date_time": "05/12/2026 15:25",
            "track": "SAINT-CLOUD",
            "dis_psf": "1400/GAZ",
            "horse": "NAJM AL-LAYL",
            "pds": "59.5",
            "jockey": "Guyon",
            "jh": "4",
            "rest_days": "15j",
            "arr_prt": "5/12",
            "last_8_races": "5/12 4/14 1/11 3/10 6/9 2/13 4/12 2/10",
            "last_600m": '35"70',
            "last_400m": '23"30',
            "last_200m": '11\'39"15',
            "positions_history": [
                "600m:2 -> 400m:3 -> 200m:4 -> Fin:5",
                "600m:3 -> 400m:4 -> 200m:5 -> Fin:4",
                "600m:5 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:3",
                "600m:4 -> 400m:3 -> 200m:2 -> Fin:6",
            ],
        },
        {
            "num": "4",
            "date_time": "05/12/2026 16:00",
            "track": "LYON-PARILLY",
            "dis_psf": "1800/PSF",
            "horse": "SHAMS AL-SHARQ",
            "pds": "57.0",
            "jockey": "Pasquier",
            "jh": "0",
            "rest_days": "31j",
            "arr_prt": "2/15",
            "last_8_races": "2/15 3/12 5/14 1/10 2/11 6/13 2/9 4/12",
            "last_600m": '36"45',
            "last_400m": '23"75',
            "last_200m": '11\'28"90',
            "positions_history": [
                "600m:9 -> 400m:6 -> 200m:4 -> Fin:2",
                "600m:8 -> 400m:5 -> 200m:3 -> Fin:3",
                "600m:7 -> 400m:7 -> 200m:6 -> Fin:5",
                "600m:5 -> 400m:3 -> 200m:1 -> Fin:1",
                "600m:7 -> 400m:5 -> 200m:3 -> Fin:2",
            ],
        },
        {
            "num": "5",
            "date_time": "05/12/2026 16:35",
            "track": "PAU",
            "dis_psf": "1500/PSF",
            "horse": "AL-SULTAN",
            "pds": "58.5",
            "jockey": "Mendizabal",
            "jh": "3",
            "rest_days": "12j",
            "arr_prt": "9/14",
            "last_8_races": "9/14 7/11 8/13 6/10 5/12 7/9 9/14 4/11",
            "last_600m": '37"55',
            "last_400m": '24"85',
            "last_200m": '12\'15"40',
            "positions_history": [
                "600m:8 -> 400m:9 -> 200m:9 -> Fin:9",
                "600m:7 -> 400m:8 -> 200m:7 -> Fin:7",
                "600m:10 -> 400m:10 -> 200m:9 -> Fin:8",
                "600m:6 -> 400m:6 -> 200m:6 -> Fin:6",
                "600m:9 -> 400m:8 -> 200m:7 -> Fin:5",
            ],
        },
    ]

    rank_stage_fastest_to_slowest(raw_races, "last_600m", "stage_600m")
    rank_stage_fastest_to_slowest(raw_races, "last_400m", "stage_400m")
    rank_stage_fastest_to_slowest(raw_races, "last_200m", "stage_200m")

    formatted_races = []
    for idx, race in enumerate(raw_races, start=1):
        history = normalize_history(race.get("positions_history", []))
        race_copy = dict(race)
        race_copy["horse_num"] = format_horse_number(race, idx)
        race_copy["positions_history"] = history
        race_copy["positions_chain"] = " | ".join(history) if history else "-"
        formatted_races.append(race_copy)

    output = {
        "updated_at": now_iso,
        "ranking_order": "fastest_to_slowest",
        "race_info": race_info,
        "races": formatted_races,
    }

    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
