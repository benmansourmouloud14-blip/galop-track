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


def rank_stage_fastest_to_slowest(races, raw_key, out_key):
    entries = []
    for idx, r in enumerate(races):
        raw_val = str(r.get(raw_key, "")).strip()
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


def main():
    now_iso = datetime.now(timezone.utc).isoformat()

    raw_races = [
        {
            "date_time": "05/12/2026 14:15",
            "track": "CHANTILLY",
            "dis_psf": "1200/PSF",
            "horse": "AL HAKEEM",
            "pds": "58.5",
            "jockey": "Barzalona",
            "jh": "3",
            "rest_days": "21j",
            "arr_prt": "2/14",
            "last_8_races": "2/14 5/12 1/10 3/11 4/13 2/9 6/14 1/8",
            "last_600m": '35"80',
            "last_400m": '23"40',
            "last_200m": '11"35',
            "positions_history": [
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:2",
                "600m:8 -> 400m:5 -> 200m:7 -> Fin:2",
                "600m:7 -> 400m:7 -> 200m:1 -> Fin:2",
                "600m:9 -> 400m:4 -> 200m:3 -> Fin:2",
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:2",
            ],
        },
        {
            "date_time": "05/12/2026 14:50",
            "track": "DEAUVILLE",
            "dis_psf": "1600/PSF",
            "horse": "ZAYYAN",
            "pds": "57.0",
            "jockey": "Soumillon",
            "jh": "0",
            "rest_days": "45j",
            "arr_prt": "6/13",
            "last_8_races": "6/13 2/12 3/11 1/9 4/14 5/10 2/8 3/12",
            "last_600m": '36"90',
            "last_400m": '24"30',
            "last_200m": '12"10',
            "positions_history": [
                "600m:3 -> 400m:5 -> 200m:2 -> Fin:6",
                "600m:5 -> 400m:3 -> 200m:2 -> Fin:2",
                "600m:8 -> 400m:6 -> 200m:4 -> Fin:3",
                "600m:4 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:7 -> 400m:5 -> 200m:4 -> Fin:4",
            ],
        },
        {
            "date_time": "05/12/2026 15:25",
            "track": "SAINT-CLOUD",
            "dis_psf": "1400/GAZ",
            "horse": "EBN AL-NILE",
            "pds": "59.0",
            "jockey": "Guyon",
            "jh": "2",
            "rest_days": "18j",
            "arr_prt": "1/12",
            "last_8_races": "1/12 3/14 2/11 4/10 1/9 2/13 5/12 1/10",
            "last_600m": '35"45',
            "last_400m": '23"15',
            "last_200m": '11"18',
            "positions_history": [
                "600m:5 -> 400m:3 -> 200m:1 -> Fin:1",
                "600m:6 -> 400m:4 -> 200m:2 -> Fin:3",
                "600m:4 -> 400m:2 -> 200m:2 -> Fin:2",
                "600m:7 -> 400m:5 -> 200m:4 -> Fin:4",
                "600m:3 -> 400m:2 -> 200m:1 -> Fin:1",
            ],
        },
        {
            "date_time": "05/12/2026 16:00",
            "track": "LYON-PARILLY",
            "dis_psf": "1800/PSF",
            "horse": "RAAD AL-JAZEERA",
            "pds": "56.5",
            "jockey": "Pasquier",
            "jh": "1",
            "rest_days": "28j",
            "arr_prt": "4/15",
            "last_8_races": "4/15 1/12 6/14 2/10 3/11 5/13 1/9 4/12",
            "last_600m": '36"30',
            "last_400m": '23"85',
            "last_200m": '11"68',
            "positions_history": [
                "600m:8 -> 400m:6 -> 200m:5 -> Fin:4",
                "600m:4 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:9 -> 400m:8 -> 200m:7 -> Fin:6",
                "600m:5 -> 400m:3 -> 200m:2 -> Fin:2",
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:3",
            ],
        },
        {
            "date_time": "05/12/2026 16:35",
            "track": "PAU",
            "dis_psf": "1500/PSF",
            "horse": "SAHARA STAR",
            "pds": "57.5",
            "jockey": "Mendizabal",
            "jh": "4",
            "rest_days": "14j",
            "arr_prt": "8/14",
            "last_8_races": "8/14 5/11 7/13 3/10 6/12 4/9 8/14 2/11",
            "last_600m": '37"40',
            "last_400m": '24"90',
            "last_200m": '12"55',
            "positions_history": [
                "600m:7 -> 400m:7 -> 200m:8 -> Fin:8",
                "600m:6 -> 400m:6 -> 200m:5 -> Fin:5",
                "600m:10 -> 400m:9 -> 200m:8 -> Fin:7",
                "600m:4 -> 400m:3 -> 200m:3 -> Fin:3",
                "600m:8 -> 400m:7 -> 200m:6 -> Fin:6",
            ],
        },
    ]

    rank_stage_fastest_to_slowest(raw_races, "last_600m", "stage_600m")
    rank_stage_fastest_to_slowest(raw_races, "last_400m", "stage_400m")
    rank_stage_fastest_to_slowest(raw_races, "last_200m", "stage_200m")

    formatted_races = []
    for race in raw_races:
        history = normalize_history(race.get("positions_history", []))
        race_copy = dict(race)
        race_copy["positions_history"] = history
        race_copy["positions_chain"] = " | ".join(history) if history else "-"
        formatted_races.append(race_copy)

    output = {
        "updated_at": now_iso,
        "ranking_order": "fastest_to_slowest",
        "races": formatted_races,
    }

    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
