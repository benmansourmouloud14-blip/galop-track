def _parse_runner_chunk(chunk: str, distance: str) -> dict | None:
    clean_chunk = re.sub(r"\s+", " ", chunk).strip()
    if not clean_chunk:
        return None

    # استبعاد الترويسات والإحصاءات العامة وشروط السباق
    if re.search(
        r"(?i)^(Propriétaires|Poulains|Pouliches|Entraîneurs|Origines|Arrivée\s*:|Mutuel\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé|Parcours\s+n°|Référence\s*:|Pour\s+pouliches|Pour\s+tous|Les\s+remises|Cette\s+épreuve|\d+\s+Engts)",
        clean_chunk,
    ):
        return None

    # مطابقة: <رقم1> <مالك> <رقم2> <اسم الحصان> <باقي السطر>
    m = re.match(
        r"^\d{1,2}\s+.+?\s+(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,55}?)(?=\s+(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ]|\s+\d{2}(?:,\d+)?\b|\s+~|\s*$)(.*)$",
        clean_chunk,
    )
    if not m:
        return None

    h_num = _clean_dash(m.group(1))
    if not h_num.isdigit() or not (1 <= int(h_num) <= 35):
        return None

    raw_horse = _clean_dash(m.group(2))
    if raw_horse == "-":
        return None

    horse_name = re.sub(
        r"(?:\s+(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|AQ|A|SF|AA|AR|AC|AK))+$",
        "",
        raw_horse,
        flags=re.IGNORECASE,
    ).strip()
    horse_name = re.sub(r"(?:gh|h|g|b|gr|al|n\.)$", "", horse_name).strip()
    horse_name = _clean_dash(horse_name)

    if horse_name == "-" or re.fullmatch(r"(?:[A-Z]{1,3}\.?\s*){1,4}", horse_name):
        return None

    tail = _clean_dash(m.group(3))

    # استخراج الفارس (يدعم J. Hondier، JF. Rambur، Mme ...، إلخ)
    j_match = re.search(
        r"\b((?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*(?:\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*)?)(?=\s+\d{2}(?:,\d+)?\b|\s+~|\s*$)",
        tail,
    )
    jockey = _clean_dash(j_match.group(1)) if j_match else "-"

    # استخراج سجل الأداء إذا بدأ بـ <رقم>j ، وإلا يبقى "-"
    perf_match = re.search(r"\b(\d+j(?:\s+[0-9A-Za-z\(\)]+)*)$", tail)
    last_6_races = _clean_dash(perf_match.group(1)) if perf_match else "-"

    comment_parts = []
    if jockey != "-":
        comment_parts.append(f"J: {jockey}")
    if last_6_races != "-":
        comment_parts.append(f"Perf: {last_6_races}")
    comment = " | ".join(comment_parts) if comment_parts else "-"

    return {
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
