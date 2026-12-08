def _extract_runners_from_section(sec_text: str, distance: str) -> list[dict[str, Any]]:
    horses: list[dict[str, Any]] = []
    seen_nums: set[str] = set()

    for line in sec_text.splitlines():
        clean = re.sub(r"\s+", " ", line).strip()
        if not clean:
            continue

        m = re.match(
            r"^(?:\d{1,2}\s+)?(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{1,35}?)(?=\s+(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|AQ|A|SF|AA|AR|AC|AK)\b|\s+\d{2}(?:,\d+)?\b|\s*$)",
            clean,
        )
        if not m:
            continue

        num = m.group(1).strip()
        if not num.isdigit() or not (1 <= int(num) <= 25) or num in seen_nums:
            continue

        horse_name = _clean_horse_name(m.group(2))
        if horse_name == "-":
            continue

        seen_nums.add(num)
        horses.append(
            {
                "horse_num": num,
                "num": num,
                "horse": horse_name,
                "pds": "-",
                "jockey": "-",
                "jh": "-",
                "rest_days": "-",
                "arr_prt": "-",
                "last_6_races": "-",
                "last_600m": "-",
                "last_400m": "-",
                "last_200m": "-",
                "avg_speed": "-",
                "avg_earnings": "-",
                "avg_200m_6r": "-",
                "last_race_comment": "-",
                "distance": distance,
                "positions_history": [],
                "history": [],
            }
        )

    return horses
