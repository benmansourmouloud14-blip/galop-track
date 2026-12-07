
import json
from pathlib import Path


def clean(value):
    if value is None or str(value).strip() == "":
        return "-"
    return str(value).strip()


def get_races(data):
    # Format with multiple races
    if isinstance(data.get("races"), list):
        return data["races"]

    # Format with one race
    if isinstance(data.get("horses"), list):
        return [{
            "race_info": data.get("race_info", {}),
            "horses": data["horses"]
        }]

    return []


def make_row(horse):
    segments = horse.get("segments") or []

    segment_lines = []

    for seg in segments:
        segment_lines.append(
            f'{clean(seg.get("from"))} → '
            f'{clean(seg.get("to"))}: '
            f'{clean(seg.get("segment_time"))} '
            f'(cumul: {clean(seg.get("cumulative_time"))}, '
            f'vitesse: {clean(seg.get("avg_speed"))})'
        )

    details = [
        f'Jockey: {clean(horse.get("jockey"))}',
        f'Arrivée: {clean(horse.get("rank"))}',
        f'Temps officiel: {clean(horse.get("official_time"))}',
        f'Vitesse maximale: {clean(horse.get("max_speed"))}',
        f'Tronçon rapide: {clean(horse.get("fastest_segment"))}',
        'Tracking: ' + (
            " | ".join(segment_lines)
            if segment_lines else "-"
        )
    ]

    return {
        "N°": clean(horse.get("number")),
        "CHEVAL": clean(horse.get("horse")),
        "HIST_COUNT": "-",
        "MOY VTS": "-",
        "MOY G.": "-",
        "MOY 200M": "-",
        "200M +/-100": "-",
        "J/H": "-",
        "COMMENTAIRE": " | ".join(details)
    }


def main():
    source = Path("tracking_extracted.json")

    if not source.exists():
        raise FileNotFoundError(
            "tracking_extracted.json introuvable"
        )

    with source.open(encoding="utf-8") as f:
        data = json.load(f)

    source_races = get_races(data)
    output_races = []

    for item in source_races:
        info = item.get("race_info") or {}
        horses = item.get("horses") or []

        rows = [
            make_row(h)
            for h in horses
            if isinstance(h, dict)
            and h.get("horse")
        ]

        if not rows:
            print(
                "Skipped race without horse data:",
                info.get("race", "-")
            )
            continue

        race_id = "_".join([
            clean(info.get("date")),
            clean(info.get("track")),
            clean(info.get("race"))
        ]).replace(" ", "_")

        race = {
            "id": race_id,
            "header": {
                "track": clean(info.get("track")),
                "date": clean(info.get("date")),
                "race": clean(info.get("race")),
                "distance": (
                    str(info["distance"]) + "m"
                    if info.get("distance") is not None
                    else "-"
                ),
                "race_type": "-",
                "surface": "-"
            },
            "rows": rows
        }

        output_races.append(race)

    if not output_races:
        raise ValueError(
            "Aucun cheval valide dans les courses."
        )

    output_dir = Path("data")
    output_dir.mkdir(exist_ok=True)

    result = {
        "races": output_races
    }

    destination = output_dir / "synthese.json"

    with destination.open("w", encoding="utf-8") as f:
        json.dump(
            result,
            f,
            ensure_ascii=False,
            indent=2
        )

    total_horses = sum(
        len(r["rows"]) for r in output_races
    )

    print("Synthese generated successfully.")
    print("Races:", len(output_races))
    print("Horses:", total_horses)
    print("Output:", destination)


if __name__ == "__main__":
    main()
