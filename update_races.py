import json
from datetime import datetime, timezone


def calc_rest_days(race_dt_str: str, prev_date_str: str | None) -> str:
    if not prev_date_str:
        return "-"
    race_dt = datetime.strptime(race_dt_str.split(" - ")[0], "%d/%m/%Y").date()
    prev_dt = datetime.strptime(prev_date_str, "%d/%m/%Y").date()
    diff = (race_dt - prev_dt).days
    return f"{max(diff, 0)}j"


def build_races_data():
    # سجل تاريخي للخيول مرتب من الأحدث إلى الأقدم
    # كل سجل يحتوي على: التاريخ، المركز، عدد المشاركين، وزمن/نتيجة آخر 200م
    horse_history = {
        "حصان أ": [
            {"date": "14/11/2026", "pos": 2, "runners": 14, "last_200m": "3/11.74"},
            {"date": "28/10/2026", "pos": 5, "runners": 9, "last_200m": "4/11.89"},
            {"date": "10/10/2026", "pos": 1, "runners": 12, "last_200m": "1/11.65"},
            {"date": "22/09/2026", "pos": 4, "runners": 10, "last_200m": "2/11.80"},
        ],
        "حصان ب": [
            {"date": "21/10/2026", "pos": 6, "runners": 12, "last_200m": "2/12.08"},
            {"date": "02/10/2026", "pos": 3, "runners": 10, "last_200m": "3/11.95"},
        ],
    }

    upcoming_entries = [
        {
            "date_time": "05/12/2026 - 14:15",
            "track": "CHANTILLY",
            "distance": "1200m",
            "horse": "حصان أ",
            "jockey": "M. Barzalona",
            "jh": 3,
        },
        {
            "date_time": "05/12/2026 - 14:50",
            "track": "DEAUVILLE",
            "distance": "1600m",
            "horse": "حصان ب",
            "jockey": "C. Soumillon",
            "jh": 0,
        },
    ]

    rows = []
    for entry in upcoming_entries:
        history = horse_history.get(entry["horse"], [])
        last_8 = history[:8]

        last_race = f"{last_8[0]['pos']}/{last_8[0]['runners']}" if last_8 else "-"
        last_8_str = " ـ ".join(f"{r['pos']}/{r['runners']}" for r in last_8) if last_8 else "-"
        rest_days = calc_rest_days(entry["date_time"], last_8[0]["date"] if last_8 else None)
        last_200m = last_8[0]["last_200m"] if last_8 else "-"

        rows.append({
            "date_time": entry["date_time"],
            "track": entry["track"],
            "distance": entry["distance"],
            "horse": entry["horse"],
            "jockey": entry["jockey"],
            "jh": entry["jh"],
            "rest_days": rest_days,
            "last_race": last_race,
            "last_8_races": last_8_str,
            "last_200m": last_200m,
        })

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "races": rows,
    }


def main():
    data = build_races_data()
    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("races.json updated with historical horse records.")


if __name__ == "__main__":
    main()
