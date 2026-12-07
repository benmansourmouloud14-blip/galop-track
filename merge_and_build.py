
import json
from pathlib import Path


def clean(value):
    if value is None or str(value).strip() == "":
        return "-"
    return str(value).strip()


def make_row(horse):
    segments = horse.get("segments") or []

    segment_text = []
    for seg in segments:
        segment_text.append(
            f'{clean(seg.get("from"))} → '
            f'{clean(seg.get("to"))}: '
            f'{clean(seg.get("segment_time"))}'
        )

    details = [
        f'Jockey: {clean(horse.get("jockey"))}',
        f'Rang: {clean(horse.get("rank"))}',
        f'Temps: {clean(horse.get("official_time"))}',
        f'Vitesse max: {clean(horse.get("max_speed"))}',
        f'Tronçon rapide: {clean(horse.get("fastest_segment"))}',
        'Segments: ' + (
            " | ".join(segment_text) if segment_text else "-"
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

    info = data.get("race_info", {})
    horses = data.get("horses", [])

    if not horses:
        raise ValueError(
            "Aucun cheval extrait. Synthese non generee."
        )

    rows = [
        make_row(h)
        for h in horses
        if isinstance(h, dict)
    ]

    if not rows:
        raise ValueError("Aucune ligne valide.")

    race = {
        "id": clean(info.get("race")),
        "reunion": clean(info.get("reunion")),
        "header": {
            "track": clean(info.get("track")),
            "date": clean(info.get("date")),
            "race": clean(info.get("race")),
            "distance": (
                str(info["distance"]) + "m"
                if info.get("distance") else "-"
            ),
            "race_type": "-",
            "surface": "-"
        },
        "rows": rows
    }

    output = Path("data")
    output.mkdir(exist_ok=True)

    with (output / "synthese.json").open(
        "w", encoding="utf-8"
    ) as f:
        json.dump(
            {"races": [race]},
            f,
            ensure_ascii=False,
            indent=2
        )

    print("Synthese generated successfully.")
    print("Horses:", len(rows))
    print("Output: data/synthese.json")


if __name__ == "__main__":
    main()
