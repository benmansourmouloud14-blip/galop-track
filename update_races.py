import json
import os
import re
from datetime import datetime, timezone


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


def parse_date_tuple(val):
    if not val:
        return (0, 0, 0)
    s = str(val).strip()
    if not s or s == "-":
        return (0, 0, 0)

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

    return (0, 0, 0)


def parse_number(val):
    if val is None:
        return None
    s = str(val).strip().replace(",", ".")
    m = re.search(r"(-?\d+(?:\.\d+)?)", s)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _sum_last_segments(segments, count):
    if not isinstance(segments, list) or not segments:
        return "-"
    secs = []
    for seg in segments[-count:]:
        if not isinstance(seg, dict):
            continue
        val = parse_number(seg.get("segment_time"))
        if val is not None:
            secs.append(val)
    if not secs:
        return "-"
    return f"{sum(secs):.2f}s"


def _extract_200m_value(horse_obj):
    if not isinstance(horse_obj, dict):
        return None
    segs = horse_obj.get("segments")
    if isinstance(segs, list) and segs:
        last_val = parse_number(segs[-1].get("segment_time"))
        if last_val is not None:
            return last_val
    return parse_number(horse_obj.get("last_200m"))


def _compute_avg_200m_up_to_6(history_items, current_200m_val):
    vals = []
    if current_200m_val is not None:
        vals.append(current_200m_val)
    for item in history_items:
        if len(vals) >= 6:
            break
        v = parse_number(item.get("last_200m"))
        if v is not None:
            vals.append(v)
    if not vals:
        return "-"
    return f"{(sum(vals) / len(vals)):.2f}s"


def _compute_avg_speed(history_items, current_speed_val):
    vals = []
    if current_speed_val is not None:
        vals.append(current_speed_val)
    for item in history_items:
        v = parse_number(item.get("speed"))
        if v is not None:
            vals.append(v)
    if not vals:
        return "-"
    return f"{(sum(vals) / len(vals)):.2f}"


def _compute_avg_earnings(history_items, current_earnings_val):
    vals = []
    if current_earnings_val is not None:
        vals.append(current_earnings_val)
    for item in history_items:
        v = parse_number(item.get("earnings"))
        if v is not None:
            vals.append(v)
    if not vals:
        return "-"
    return f"{(sum(vals) / len(vals)):.0f}€"


def build_races_payload(tracking_path="tracking_extracted.json"):
    now_iso = datetime.now(timezone.utc).isoformat()
    if not os.path.exists(tracking_path):
        return {
            "updated_at": now_iso,
            "active_race": None,
            "archive_races": [],
        }

    try:
        with open(tracking_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
    except Exception:
        return {
            "updated_at": now_iso,
            "active_race": None,
            "archive_races": [],
        }

    raw_races = raw_data.get("races") if isinstance(raw_data, dict) else []
    if not isinstance(raw_races, list) or not raw_races:
        return {
            "updated_at": now_iso,
            "active_race": None,
            "archive_races": [],
        }

    # ترتيب السباقات من الأحدث تاريخاً إلى الأقدم
    indexed_races = []
    for idx, r in enumerate(raw_races):
        if not isinstance(r, dict):
            continue
        r_info = r.get("race_info") if isinstance(r.get("race_info"), dict) else {}
        horses = r.get("horses") if isinstance(r.get("horses"), list) else []
        if not horses:
            continue
        d_str = str(r_info.get("date") or "-").strip()
        indexed_races.append({
            "idx": idx,
            "date_tuple": parse_date_tuple(d_str),
            "date": d_str,
            "track": str(r_info.get("track") or "-").strip() or "-",
            "race_code": str(r_info.get("race") or f"C{idx + 1}").strip() or f"C{idx + 1}",
            "distance": f"{r_info.get('distance')}m" if r_info.get("distance") else "-",
            "horses": horses,
        })

    if not indexed_races:
        return {
            "updated_at": now_iso,
            "active_race": None,
            "archive_races": [],
        }

    indexed_races.sort(key=lambda x: (x["date_tuple"], x["idx"]), reverse=True)

    # تجميع سجل سابق (حتى 8 سباقات من الأحدث للأقدم) لكل حصان من بقية السباقات
    history_by_horse = {}
    for other in indexed_races[1:]:
        for h in other["horses"]:
            if not isinstance(h, dict):
                continue
            h_name = str(h.get("horse") or "").strip().upper()
            if not h_name:
                continue
            segs = h.get("segments") if isinstance(h.get("segments"), list) else []
            rank_val = h.get("rank")
            total_h = len(other["horses"])
            entry_item = {
                "date": other["date"],
                "date_tuple": other["date_tuple"],
                "track": other["track"],
                "distance": other["distance"],
                "pos_run": f"→ {rank_val}/{total_h}" if rank_val else "-",
                "last_600m": _sum_last_segments(segs, 3),
                "last_200m": _sum_last_segments(segs, 1),
                "speed": str(h.get("max_speed") or "-").strip() or "-",
                "earnings": "-",
            }
            history_by_horse.setdefault(h_name, []).append(entry_item)

    def build_race_block(race_obj):
        formatted_horses = []
        for h_idx, h in enumerate(race_obj["horses"], start=1):
            if not isinstance(h, dict):
                continue
            h_name = str(h.get("horse") or "-").strip()
            h_key = h_name.upper()
            hist_list = sorted(
                history_by_horse.get(h_key, []),
                key=lambda item: item["date_tuple"],
                reverse=True,
            )[:8]

            clean_hist = [{k: v for k, v in item.items() if k != "date_tuple"} for item in hist_list]
            cur_200m_val = _extract_200m_value(h)
            cur_speed_val = parse_number(h.get("max_speed"))
            cur_earnings_val = None

            comment_val = str(h.get("comment") or h.get("last_race_comment") or "-").strip() or "-"

            formatted_horses.append({
                "num": str(h.get("number") or h_idx),
                "horse": h_name,
                "avg_speed": _compute_avg_speed(clean_hist, cur_speed_val),
                "avg_earnings": _compute_avg_earnings(clean_hist, cur_earnings_val),
                "avg_200m_6r": _compute_avg_200m_up_to_6(clean_hist, cur_200m_val),
                "last_race_comment": comment_val,
                "history": clean_hist,
            })

        return {
            "title": f"{race_obj['track']} — {race_obj['race_code']} ({race_obj['distance']})",
            "track": race_obj["track"],
            "date": race_obj["date"],
            "horses": formatted_horses,
        }

    active_race = build_race_block(indexed_races[0])
    archive_races = [build_race_block(r) for r in indexed_races[1:]]

    return {
        "updated_at": now_iso,
        "active_race": active_race,
        "archive_races": archive_races,
    }


def main():
    payload = build_races_payload("tracking_extracted.json")
    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
