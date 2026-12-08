def _parse_runner_line(line: str, distance: str) -> dict | None:
    clean_line = re.sub(r"\s+", " ", line).strip()
    if not clean_line:
        return None

    # تجاهل الترويسات والنتائج والإحصاءات العامة فقط
    if re.search(
        r"(?i)^(Propriétaires|Poulains|Pouliches|Entraîneurs|Origines|Arrivée\s*:|Mutuel\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé|\d+\s+Engts)",
        clean_line,
    ):
        return None

    # نمط يلتقط: <رقم1> <مالك> <رقم2> <اسم الحصان> <رموز اختيارية ملتصقة> <الفارس> <الباقي>
    m = re.match(
        r"^\d{1,2}\s+(.+?)\s+(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,55}?)"
        r"(?:gh|h|g|b|gr|al|n\.)?(?=\s+(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ])(.*)$",
        clean_line,
    )
    if not m:
        return None

    h_num = _clean_dash(m.group(2))
    num_int = int(h_num) if h_num.isdigit() else -1
    if num_int < 1 or num_int > 35:
        return None

    raw_horse_block = _clean_dash(m.group(3))
    if raw_horse_block == "-":
        return None

    # إزالة رموز الأصل/النوع إن ظهرت في نهاية الاسم دون تخمين
    horse_name = re.sub(
        r"(?:\s+(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|AQ|A|SF|AA|AR|AC|AK))+$",
        "",
        raw_horse_block,
        flags=re.IGNORECASE,
    ).strip()
    horse_name = _clean_dash(horse_name)

    if horse_name == "-" or re.fullmatch(r"(?:[A-Z]{1,3}\.?\s*){1,4}", horse_name):
        return None

    rest = m.group(4).strip()

    # استخراج اسم الفارس (مثل J. Hondier أو JF. Rambur أو Mme L. Neprasova)
    j_match = re.match(
        r"^((?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*(?:\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*)?)(?=\s+\d+(?:,\d+)?|\s+~|\s*$)",
        rest,
    )
    jockey = _clean_dash(j_match.group(1)) if j_match else "-"

    perf_match = re.search(r"(\d+j\s+.*)$", rest)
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

