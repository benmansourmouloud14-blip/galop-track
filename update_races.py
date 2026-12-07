import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from html import unescape


def strip_race_prefix(val):
    if not val:
        return "-"
    s = str(val).strip()
    s = re.sub(r"^\s*\d+\s*-\s*/\s*", "", s)
    return s.strip() or "-"


def parse_flexible_time_to_seconds(time_str):
    if not time_str:
        return None
    s = strip_race_prefix(time_str)

    m_three = re.search(r"(\d+)\s*'\s*(\d+)\s*['\"]\s*(\d+)", s)
    if m_three:
        mins = int(m_three.group(1))
        secs = int(m_three.group(2))
        frac_str = m_three.group(3)
        frac = int(frac_str) / (10 ** len(frac_str))
        return mins * 60 + secs + frac

    m_mm_ss = re.search(r"^(\d{1,2}):(\d{2}(?:\.\d+)?)$", s)
    if m_mm_ss:
        return int(m_mm_ss.group(1)) * 60 + float(m_mm_ss.group(2))

    m_two = re.search(r"(\d+)\s*\"\s*(\d+)(?:\s*['\"]\s*(\d+))?", s)
    if m_two:
        secs = int(m_two.group(1))
        frac_combined = m_two.group(2) + (m_two.group(3) or "")
        frac = int(frac_combined) / (10 ** len(frac_combined))
        return secs + frac

    m_num = re.search(r"(\d+(?:\.\d+)?)", s)
    if m_num:
        return float(m_num.group(1))

    return None


def clean_html_to_lines(html_text):
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", html_text, flags=re.S | re.I)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", html_text, flags=re.S | re.I)
    text = re.sub(r"</?(tr|div|p|li|br|h[1-6]|td|th)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    lines = []
    for raw_line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", raw_line).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def extract_times_from_text(text):
    pattern = r"(?:\d+\s*'\s*)?\d+\s*['\"]\s*\d+(?:\s*['\"]\s*\d+)?"
    return [m.strip() for m in re.findall(pattern, text or "")]


def parse_raw_lines_to_races(lines):
    extracted = []
    current = None

    for line in lines:
        m_horse = re.match(r"^#?(\d{1,2})\s+([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ0-9'\-\s\.]{1,30})$", line)
        if m_horse:
            if current and current.get("horse"):
                extracted.append(current)
            current = {
                "num": m_horse.group(1),
                "horse": m_horse.group(2).strip(),
                "pds": "-",
                "jockey": "-",
                "jh": "-",
                "rest_days": "-",
                "arr_prt": "-",
                "last_8_races": "-",
                "last_600m": "-",
                "last_400m": "-",
                "last_200m": "-",
                "positions_history": [],
                "segments": [],
            }
            continue

        if current is None:
            continue

        finish_tokens = re.findall(r"\b\d{1,2}\s*/\s*\d{1,2}\b", line)
        if len(finish_tokens) >= 2 and current["last_8_races"] == "-":
            current["last_8_races"] = " ".join(finish_tokens[:8])
            if current["arr_prt"] == "-":
                current["arr_prt"] = finish_tokens[0]

        times = extract_times_from_text(line)
        if times:
            if current["last_600m"] == "-":
                current["last_600m"] = times[0]
            if len(times) >= 2 and current["last_400m"] == "-":
                current["last_400m"] = times[1]
            if len(times) >= 3 and current["last_200m"] == "-":
                current["last_200m"] = times[2]
            elif len(times) == 1 and current["last_600m"] != "-" and current["last_200m"] == "-":
                current["last_200m"] = times[0]

        if re.search(r"\b(?:600m|400m|200m|Fin)\s*:\s*\d+\b", line, flags=re.I):
            if len(current["positions_history"]) < 5:
                current["positions_history"].append(line)

        m_pds = re.search(r"\b(\d{2}(?:[.,]\d)?)\s*(?:kg)?\b", line, flags=re.I)
        if m_pds and current["pds"] == "-":
            val_pds = float(m_pds.group(1).replace(",", "."))
            if 45.0 <= val_pds <= 75.0:
                current["pds"] = f"{val_pds:.1f}"

        m_rest = re.search(r"\b(\d{1,3})\s*j(?:ours)?\b", line, flags=re.I)
        if m_rest and current["rest_days"] == "-":
            current["rest_days"] = f"{m_rest.group(1)}j"

    if current and current.get("horse"):
        extracted.append(current)

    return extracted


def fetch_url_text(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _sum_last_segments(segments, count):
    valid_secs = []
    for seg in segments[-count:]:
        sec = parse_flexible_time_to_seconds(seg.get("segment_time"))
        if sec is not None:
            valid_secs.append(sec)
    if not valid_secs:
        return "-"
    return f"{sum(valid_secs):.2f}s"


def _extract_t4_t5_arr(segments, rank_val):
    t4_val = None
    t5_val = None

    for seg in segments:
        if not isinstance(seg, dict):
            continue
        label = str(seg.get("segment") or seg.get("name") or seg.get("stage") or "").strip().upper()
        pos = seg.get("rank")
        if pos is None:
            pos = seg.get("position")
        if pos is None:
            pos = seg.get("pos")

        if pos is not None and str(pos).strip() != "":
            pos_str = str(pos).strip()
            if label == "T4":
                t4_val = pos_str
            elif label == "T5":
                t5_val = pos_str

    if t4_val is None and t5_val is None and len(segments) >= 2:
        for seg in segments[-2:]:
            if not isinstance(seg, dict):
                continue
            label = str(seg.get("segment") or seg.get("name") or seg.get("stage") or "").strip().upper()
            pos = seg.get("rank") if seg.get("rank") is not None else seg.get("position")
            if pos is not None and str(pos).strip() != "":
                if "4" in label and t4_val is None:
                    t4_val = str(pos).strip()
                elif "5" in label and t5_val is None:
                    t5_val = str(pos).strip()

    arr_str = str(rank_val).strip() if rank_val is not None and str(rank_val).strip() != "" else ""

    parts = [p for p in [t4_val, t5_val] if p]
    if parts and arr_str:
        return f"{'  '.join(parts)}  →  {arr_str}"
    if parts:
        return "  ".join(parts)
    if arr_str:
        return f"→  {arr_str}"
    return "-"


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

    first_race = races_list[0] if isinstance(races_list[0], dict) else {}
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


def rank_last_race_batch(races, raw_key, out_key):
    entries = []
    for idx, r in enumerate(races):
        clean_val = strip_race_prefix(r.get(raw_key, ""))
        r[raw_key] = clean_val
        sec = parse_flexible_time_to_seconds(clean_val)
        entries.append((idx, clean_val, sec))

    valid_entries = [e for e in entries if e[2] is not None]
    valid_entries.sort(key=lambda item: item[2])

    total_valid = len(valid_entries)
    rank_map = {}

    for pos_idx, (orig_idx, clean_val, sec) in enumerate(valid_entries, start=1):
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
            "time_text": clean_val or "-",
            "seconds": sec,
            "rank": pos_idx,
            "total": total_valid,
            "arrow": arrow,
            "tier": tier,
            "badge": f"{arrow} #{pos_idx}/{total_valid}",
        }

    for idx, r in enumerate(races):
        clean_val = str(r.get(raw_key, "")).strip() or "-"
        r[out_key] = rank_map.get(
            idx,
            {
                "time_text": clean_val,
                "seconds": None,
                "rank": None,
                "total": total_valid,
                "arrow": "▼",
                "tier": "NONE",
                "badge": "-",
            },
        )


def normalize_history(history):
    if not history:
        return []
    if isinstance(history, str):
        return [p.strip() for p in history.split("|") if p.strip()][:5]
    return [str(item).strip() for item in history[:5] if str(item).strip()]


def format_horse_number(race, index):
    raw_num = str(race.get("num", "")).strip() or str(index)
    digits = re.sub(r"[^\d]", "", raw_num) or str(index)
    return f"#{digits}"


def load_input_data(input_path="race_input.json", raw_text_path="race_raw.txt", tracking_path="tracking_extracted.json"):
    t_info, t_races = load_from_tracking_extracted(tracking_path)
    if t_races:
        return t_info, t_races

    empty_race_info = {
        "date": "-",
        "track": "-",
        "time": "-",
        "conditions": "-",
        "distance": "-",
        "details": "-",
    }

    race_info = dict(empty_race_info)
    races = []

    if os.path.exists(input_path):
        with open(input_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)

        if isinstance(loaded, dict):
            if isinstance(loaded.get("race_info"), dict):
                race_info.update(loaded["race_info"])

            source_url = str(loaded.get("source_url") or "").strip()
            raw_text = str(loaded.get("raw_text") or "").strip()

            if isinstance(loaded.get("races"), list) and loaded["races"]:
                races = loaded["races"]
            elif raw_text:
                parsed = parse_raw_lines_to_races(clean_html_to_lines(raw_text))
                if parsed:
                    races = parsed
            elif source_url:
                try:
                    html_or_text = fetch_url_text(source_url)
                    parsed = parse_raw_lines_to_races(clean_html_to_lines(html_or_text))
                    if parsed:
                        races = parsed
                except Exception:
                    pass
        elif isinstance(loaded, list) and loaded:
            races = loaded

    if not races and os.path.exists(raw_text_path):
        with open(raw_text_path, "r", encoding="utf-8") as f:
            parsed = parse_raw_lines_to_races(clean_html_to_lines(f.read()))
            if parsed:
                races = parsed

    return race_info, races


def main():
    now_iso = datetime.now(timezone.utc).isoformat()
    race_info, raw_races = load_input_data("race_input.json", "race_raw.txt", "tracking_extracted.json")

    races_copy = [dict(r) for r in raw_races]
    rank_last_race_batch(races_copy, "last_600m", "stage_600m")
    rank_last_race_batch(races_copy, "last_400m", "stage_400m")
    rank_last_race_batch(races_copy, "last_200m", "stage_200m")

    formatted_races = []
    for idx, race in enumerate(races_copy, start=1):
        history = normalize_history(race.get("positions_history", []))
        race["horse_num"] = format_horse_number(race, idx)
        race["positions_history"] = history
        race["positions_chain"] = " | ".join(history) if history else "-"
        if not isinstance(race.get("segments"), list):
            race["segments"] = []
        formatted_races.append(race)

    output = {
        "updated_at": now_iso,
        "ranking_order": "fastest_to_slowest_last_race",
        "race_info": race_info,
        "races": formatted_races,
    }

    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
