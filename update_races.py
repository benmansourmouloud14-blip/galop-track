import json
import os
from datetime import datetime, timezone


def calc_rest_days(race_dt_str: str, prev_date_str: str | None) -> str:
    if not prev_date_str:
        return "-"
    race_dt = datetime.strptime(race_dt_str.split("-")[0].strip(), "%d/%m/%Y").date()
    prev_dt = datetime.strptime(prev_date_str, "%d/%m/%Y").date()
    diff = (race_dt - prev_dt).days
    return f"{max(diff, 0)}j"


def format_official_200m(run: dict) -> str:
    """
    ينسق خانة 200m بالصيغة الرسمية:
    مثال: 4-/ 11'34"45 (أو يدمج الحقول المتوفرة بوضوح)
    """
    if run.get("official_200m"):
        return str(run["official_200m"]).strip()

    pos_str = str(run.get("pos_200m_label") or run.get("pos_200m") or "").strip()
    time_str = str(run.get("time_200m") or run.get("sec_200m") or "").strip()

    if pos_str and time_str:
        return f"{pos_str} {time_str}".strip()
    return time_str or pos_str or "-"


def format_positions_chain(run: dict) -> str:
    """يعرض تسلسل المراكز من 600م إلى 400م إلى 200م ثم النهاية."""
    parts = []
    for label, key in [
        ("600m", "pos_600m"),
        ("400m", "pos_400m"),
        ("200m", "pos_200m"),
        ("Fin", "pos"),
    ]:
        val = run.get(key)
        if val is not None and str(val).strip() != "":
            parts.append(f"{label}:{val}")
    return " -> ".join(parts) if parts else "-"


def format_section_cell(pos_val, time_val) -> str:
    pos_s = str(pos_val).strip() if pos_val is not None and str(pos_val).strip() != "" else ""
    time_s = str(time_val).strip() if time_val is not None and str(time_val).strip() != "" else ""
    if pos_s and time_s:
        return f"{pos_s} {time_s}"
    return time_s or pos_s or "-"


def load_tracking_source() -> tuple[dict, list]:
    """يقرأ بيانات التتبع من french_plat_tracking.json إن وُجد، وإلا يستخدم بيانات أولية لسباقات Plat الفرنسية."""
    external_file = "french_plat_tracking.json"
    if os.path.exists(external_file):
        with open(external_file, "r", encoding="utf-8") as f:
            payload = json.load(f)
        return payload.get("horse_history", {}), payload.get("upcoming_entries", [])

    horse_history = {
        "AL HAKEEM": [
            {
                "date": "14/11/2026",
                "pos": 2,
                "runners": 14,
                "ref_distance": "1200",
                "margin_note": "-/+100",
                "pos_600m": 6,
                "pos_400m": 4,
                "pos_200m": 3,
                "pos_200m_label": "4-/",
                "time_600m": "35\"80",
                "time_400m": "23\"40",
                "time_200m": '11\'34"45',
                "official_200m": '4-/ 11\'34"45',
            },
            {
                "date": "28/10/2026",
                "pos": 5,
                "runners": 9,
                "ref_distance": "1200",
                "margin_note": "-/+100",
                "pos_600m": 4,
                "pos_400m": 4,
                "pos_200m": 4,
                "pos_200m_label": "4-/",
                "time_600m": "36\"45",
                "time_400m": "23\"95",
                "time_200m": '11\'98"10',
                "official_200m": '4-/ 11\'98"10',
            },
        ],
        "ZAYYAN": [
            {
                "date": "21/10/2026",
                "pos": 6,
                "runners": 13,
                "ref_distance": "1600",
                "margin_note": "-/+100",
                "pos_600m": 3,
                "pos_400m": 5,
                "pos_200m": 2,
                "pos_200m_label": "2-/",
                "time_600m": "36\"90",
                "time_400m": "24\"30",
                "time_200m": '12\'08"25',
                "official_200m": '2-/ 12\'08"25',
            }
        ],
    }

    upcoming_entries = [
        {
            "code": "PLAT_FR",
            "country": "FR",
            "race_type": "Galop / Plat",
            "date_time": "05/12/2026 - 14:15",
            "track": "CHANTILLY",
            "distance": "1200m",
            "ref_distance": "1200",
            "margin_note": "-/+100",
            "horse": "AL HAKEEM",
            "jockey": "M. Barzalona",
            "jh": "3",
        },
        {
            "code": "PLAT_FR",
            "country": "FR",
            "race_type": "Galop / Plat",
            "date_time": "05/12/2026 - 14:50",
            "track": "DEAUVILLE",
            "distance": "1600m",
            "ref_distance": "1600",
            "margin_note": "-/+100",
            "horse": "ZAYYAN",
            "jockey": "C. Soumillon",
            "jh": "0",
        },
    ]

    return horse_history, upcoming_entries


def build_races_data() -> dict:
    horse_history, upcoming_entries = load_tracking_source()
    rows = []

    for entry in upcoming_entries:
        horse_name = entry["horse"]
        history = horse_history.get(horse_name, [])
        last_8 = history[:8]

        if last_8:
            last_run = last_8[0]
            last_race = f"{last_run['pos']}/{last_run['runners']}"
            last_8_str = " ".join(f"{r['pos']}/{r['runners']}" for r in last_8)
            rest_days = calc_rest_days(entry["date_time"], last_run.get("date"))

            ref_dist = str(last_run.get("ref_distance") or entry.get("ref_distance") or entry.get("distance", "")).strip()
            margin_note = str(last_run.get("margin_note") or entry.get("margin_note") or "-/+100").strip()
            official_200m = format_official_200m(last_run)

            last_600m = format_section_cell(last_run.get("pos_600m"), last_run.get("time_600m"))
            last_400m = format_section_cell(last_run.get("pos_400m"), last_run.get("time_400m"))
            last_200m = official_200m
            positions_chain = format_positions_chain(last_run)
        else:
            last_race = "-"
            last_8_str = "-"
            rest_days = "-"
            ref_dist = str(entry.get("ref_distance") or entry.get("distance", "-")).strip()
            margin_note = str(entry.get("margin_note") or "-/+100").strip()
            official_200m = "-"
            last_600m = "-"
            last_400m = "-"
            last_200m = "-"
            positions_chain = "-"

        rows.append(
            {
                "code": entry.get("code", "PLAT_FR"),
                "country": entry.get("country", "FR"),
                "race_type": entry.get("race_type", "Galop / Plat"),
                "date_time": entry["date_time"],
                "track": entry["track"],
                "distance": entry["distance"],
                "ref_distance": ref_dist,
                "margin_note": margin_note,
                "horse": horse_name,
                "jockey": entry["jockey"],
                "jh": entry["jh"],
                "rest_days": rest_days,
                "last_race": last_race,
                "last_8_races": last_8_str,
                "last_600m": last_600m,
                "last_400m": last_400m,
                "last_200m": last_200m,
                "official_200m": official_200m,
                "positions_chain": positions_chain,
            }
        )

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "discipline": "Galop / Plat (France)",
        "races": rows,
    }


def main() -> None:
    data = build_races_data()
    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("races.json updated with official 200m format and tracking sections.")


if __name__ == "__main__":
    main()
