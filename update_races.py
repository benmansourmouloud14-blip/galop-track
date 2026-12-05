import json
from datetime import datetime, timezone


def build_positions_chain(history):
    if not history:
        return "-"
    # نأخذ آخر 5 سباقات كحد أقصى
    last_five = [str(item).strip() for item in history[:5] if str(item).strip()]
    return " | ".join(last_five) if last_five else "-"


def main():
    now_iso = datetime.now(timezone.utc).isoformat()

    raw_races = [
        {
            "date_time": "05/12/2026 16:11",
            "track": "CHANTILLY",
            "distance": "1200m",
            "horse": "AL HAKEEM",
            "jockey": "M. BARZALONA",
            "jh": "58.5",
            "rest_days": "18j",
            "last_race": "2/14",
            "last_8_races": "2/14 5/12 1/10 3/11 4/13 2/9 6/14 1/8",
            "last_600m": "6 35\"80",
            "last_400m": "4 23\"40",
            "ref_distance": "1200",
            "margin_note": "-/+100",
            "official_200m": "4-/ 11'34\"45",
            "positions_history": [
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:2",
                "600m:8 -> 400m:5 -> 200m:7 -> Fin:2",
                "600m:7 -> 400m:7 -> 200m:1 -> Fin:2",
                "600m:9 -> 400m:4 -> 200m:3 -> Fin:2",
                "600m:6 -> 400m:4 -> 200m:3 -> Fin:2",
            ],
        },
        {
            "date_time": "05/12/2026 16:45",
            "track": "DEAUVILLE",
            "distance": "1600m",
            "horse": "ZAYYAN",
            "jockey": "C. SOUMILLON",
            "jh": "57.0",
            "rest_days": "24j",
            "last_race": "6/13",
            "last_8_races": "6/13 2/12 3/11 1/9 4/14 5/10 2/8 3/12",
            "last_600m": "3 36\"90",
            "last_400m": "5 24\"30",
            "ref_distance": "1600",
            "margin_note": "-/+100",
            "official_200m": "2-/ 12'08\"25",
            "positions_history": [
                "600m:3 -> 400m:5 -> 200m:2 -> Fin:6",
                "600m:5 -> 400m:3 -> 200m:2 -> Fin:2",
                "600m:8 -> 400m:6 -> 200m:4 -> Fin:3",
                "600m:4 -> 400m:2 -> 200m:1 -> Fin:1",
                "600m:7 -> 400m:5 -> 200m:4 -> Fin:4",
            ],
        },
    ]

    formatted_races = []
    for race in raw_races:
        history = race.get("positions_history", [])[:5]
        race_copy = dict(race)
        race_copy["positions_history"] = history
        race_copy["positions_chain"] = build_positions_chain(history)
        formatted_races.append(race_copy)

    output = {
        "updated_at": now_iso,
        "races": formatted_races,
    }

    with open("races.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
