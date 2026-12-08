def parse_race_from_pdf(pdf_path: Path) -> dict:
    raw_text = extract_text_from_pdf(pdf_path)
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    date_match = re.search(
        r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ]+\s+\d{4})\b",
        joined,
        re.IGNORECASE,
    )
    race_date = clean_or_dash(date_match.group(1) if date_match else None)

    dist_match = re.search(r"\b(\d{3,4})\s*m\b", joined, re.IGNORECASE)
    distance = clean_or_dash(f"{dist_match.group(1)}m" if dist_match else None)

    reunion_match = re.search(r"\b(R\d{1,2})\b", joined, re.IGNORECASE)
    course_match = re.search(r"\b(C\d{1,2})\b", joined, re.IGNORECASE)
    reunion = clean_or_dash(reunion_match.group(1).upper() if reunion_match else "R1")
    race_code = clean_or_dash(course_match.group(1).upper() if course_match else pdf_path.stem.upper())

    track = "-"
    for ln in lines[:8]:
        m_track = re.search(
            r"\b(PARISLONGCHAMP|CHANTILLY|SAINT-CLOUD|DEAUVILLE|FONTAINEBLEAU|MAISON-LAFFITTE|COMPIEGNE|COMPIÈGNE|LYON-PARILLY|LYON LA SOIE|TOULOUSE|BORDEAUX|MARSEILLE-BORELY|CAGNES-SUR-MER|ANGERS|NANTES|STRASBOURG|VICHY|CLAIREFONTAINE|ARGENTAN|KHEMISSET|ANFA|MEKNES|SETTAT)\b",
            ln,
            re.IGNORECASE,
        )
        if m_track:
            track = m_track.group(1).upper()
            break

    horses = []
    seen_nums = set()

    for ln in lines:
        # 1) سطر بسيط يحتوي على رقم واسم حصان فقط
        m_simple = re.match(r"^#?(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ0-9\s'\-\.]{1,35})$", ln)
        if m_simple:
            h_num = clean_or_dash(m_simple.group(1))
            h_name = clean_or_dash(m_simple.group(2))
            if h_num not in seen_nums:
                seen_nums.add(h_num)
                horses.append({
                    "horse_num": h_num,
                    "num": h_num,
                    "horse": h_name,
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
                })
            continue

        # 2) سطر برنامج يحتوي على رقم متبوع باسم حصان بأحرف كبيرة
        for m_prog in re.finditer(
            r"(?:^|\s)(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ’'\-\(\)\s]{1,35}?)(?=\s+(?:[A-ZÀ-ÖØ-öø-ÿ]{1,2}\.\s*[A-ZÀ-ÖØ-öø-ÿ]|\d{2,3}(?:,\d)?\b|~|\*|\bH\b|\bF\b|\bM\b))",
            ln,
        ):
            h_num = clean_or_dash(m_prog.group(1))
            raw_name = m_prog.group(2).strip()
            raw_name = re.sub(r"(?:IREAh|01h|gh|Ah|[A-ZÀ-ÖØ-öø-ÿ]{2,4}h|g|A)$", "", raw_name).strip()
            h_name = clean_or_dash(raw_name)
            if h_num != "-" and h_name != "-" and h_num not in seen_nums:
                seen_nums.add(h_num)
                horses.append({
                    "horse_num": h_num,
                    "num": h_num,
                    "horse": h_name,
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
                })

    return {
        "track": track,
        "reunion": reunion,
        "race_code": race_code,
        "date": race_date,
        "distance": distance,
        "source_pdf": pdf_path.name,
        "horses": horses,
    }
