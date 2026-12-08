def _extract_runners_from_section(sec_text: str, distance: str) -> list[dict[str, Any]]:
    flat = re.sub(r"\s+", " ", sec_text).strip()
    if not flat:
        return []

    # تحديد بداية كل مشارك: <رقم1> <مالك> <رقم2> <اسم الحصان>
    starts = list(
        re.finditer(
            r"(?:^|\s)(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\./&\s]{2,50}?)\s+(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,55}?)(?=\s+(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ]|\s+\d{2}(?:,\d+)?\b|\s+~|\s*$)",
            flat,
        )
    )

    horses: list[dict[str, Any]] = []
    seen_nums: set[str] = set()

    for idx, m in enumerate(starts):
        h_num = _clean_dash(m.group(3))
        if not h_num.isdigit() or not (1 <= int(h_num) <= 35):
            continue
        if h_num in seen_nums:
            continue

        horse_name = _clean_horse_name(m.group(4))
        if horse_name == "-":
            continue

        seg_start = m.start()
        seg_end = starts[idx + 1].start() if idx + 1 < len(starts) else len(flat)
        segment = flat[seg_start:seg_end]

        jockey = _extract_jockey(segment)
        perf_m = re.search(r"\b(\d+j(?:\s+[0-9A-Za-z\(\)]+)*)", segment)
        last_6_races = _clean_dash(perf_m.group(1)) if perf_m else "-"

        comment_parts: list[str] = []
        if jockey != "-":
            comment_parts.append(f"J: {jockey}")
        if last_6_races != "-":
            comment_parts.append(f"Perf: {last_6_races}")
        comment = " | ".join(comment_parts) if comment_parts else "-"

        seen_nums.add(h_num)
        horses.append(
            {
                "horse_num": h_num,
                "num": h_num,
                "horse": horse_name,
                "pds": "-",
                "jockey": jockey,
                "jh": "-",
                "rest_days": "-",
                "arr_prt": "-",
                "last_6_races": last_6_races,
                "last_600m": "-",
                "last_400m": "-",
                "last_200m": "-",
                "avg_speed": "-",
                "avg_earnings": "-",
                "avg_200m_6r": "-",
                "last_race_comment": comment,
                "distance": distance,
                "positions_history": [],
                "history": [],
            }
        )

    return horses
