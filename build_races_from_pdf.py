def _extract_jockey_from_text(text: str) -> str:
    m = re.search(
        r"\b((?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*(?:\s+[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]*)?)\s+(?=\d{2}(?:,\d+)?\b|~|\bh\b|\bg\b|\bb\b|\bgr\b|\bal\b)",
        text,
    )
    return _clean_dash(m.group(1)) if m else "-"


def _clean_horse_candidate(raw_name: str) -> str:
    s = _clean_dash(raw_name)
    if s == "-":
        return "-"
    s = re.sub(
        r"(?:\s+(?:FR|IRE|GB|GER|USA|ITY|SPA|POL|SWI|JPN|AQ|A|SF|AA|AR|AC|AK))+$",
        "",
        s,
        flags=re.IGNORECASE,
    ).strip()
    s = re.sub(r"(?:gh|h|g|b|gr|al|n\.)$", "", s).strip()
    s = _clean_dash(s)
    if not s or re.fullmatch(r"(?:[A-Z]{1,3}\.?\s*){1,4}", s):
        return "-"
    return s


def _parse_runner_chunk(chunk: str, distance: str) -> dict | None:
    clean_chunk = re.sub(r"\s+", " ", chunk).strip()
    if not clean_chunk:
        return None

    if re.search(
        r"(?i)^(Propriétaires|Poulains|Pouliches|Entraîneurs|Origines|Arrivée\s*:|Mutuel\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé)",
        clean_chunk,
    ):
        return None

    # محاولة 1: النمط الكامل <رقم1> <مالك> <رقم2> <اسم الحصان> <باقي البيانات>
    m = re.match(
        r"^\d{1,2}\s+.+?\s+(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,55}?)(?=\s+(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ]|\s+\d{2}(?:,\d+)?\b|\s+~|\s*$)(.*)$",
        clean_chunk,
    )

    # محاولة 2: إذا كان السطر يبدأ مباشرة بـ <رقم> <اسم الحصان بحروف كبيرة>
    if not m:
        m = re.match(
            r"^(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ0-9'’\-\(\)\s]{2,45}?)(?=\s+(?:Mme\.?\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s+[A-ZÀ-ÖØ-öø-ÿ]|\s+\d{2}(?:,\d+)?\b|\s+~|\s*$)(.*)$",
            clean_chunk,
        )

    if not m:
        return None

    h_num = _clean_dash(m.group(1))
    if not h_num.isdigit() or not (1 <= int(h_num) <= 35):
        return None

    horse_name = _clean_horse_candidate(m.group(2))
    if horse_name == "-":
        return None

    tail = _clean_dash(m.group(3))
    jockey = _extract_jockey_from_text(tail)

    perf_match = re.search(r"(\d+j\s+.*)$", tail)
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


def parse_race_from_text(raw_text: str, source_name: str) -> list[dict]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    track = _detect_track(joined)
    race_date = _detect_date(joined)
    reunion_m = re.search(r"\b(RÉUNION\s+\d+|R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = _clean_dash(reunion_m.group(1).upper() if reunion_m else None)
    if reunion != "-" and reunion.isdigit():
        reunion = f"R{reunion}"

    course_splits = list(re.finditer(r"(?im)^(\d{1,2}(?:re|e|ème|º)\s+Course)\b", joined))
    sections = []
    if course_splits:
        for i, match in enumerate(course_splits):
            start = match.start()
            end = course_splits[i + 1].start() if i + 1 < len(course_splits) else len(joined)
            sections.append((match.group(1).strip(), joined[start:end]))
    else:
        sections.append((Path(source_name).stem.upper(), joined))

    races_out = []
    for sec_label, sec_text in sections:
        sec_lines = [ln.strip() for ln in sec_text.splitlines() if ln.strip()]

        prix_m = re.search(
            r"(?im)^\d{1,2}(?:re|e|ème|º)\s+Course\s+(PRIX\s+[A-ZÀ-ÖØ-öø-ÿ0-9'’\-\s]{2,50}?)(?=\s*(?:\n|Opérations:|$))",
            sec_text,
        )
        prix_title = _clean_dash(prix_m.group(1) if prix_m else None)
        race_code = (
            f"{_clean_dash(sec_label)} {prix_title}".strip()
            if prix_title != "-"
            else _clean_dash(sec_label)
        )

        distance = _extract_distance_from_section(sec_text)

        # دمج الأسطر المتصلة التي لا تبدأ برقم مشارك جديد حتى لا يسقط حصان منكسر على أكثر من سطر
        grouped_chunks: list[str] = []
        for ln in sec_lines:
            if re.match(r"^\d{1,2}\s+.+?\s+\d{1,2}\s+[A-ZÀ-ÖØ-öø-ÿ]", ln):
                grouped_chunks.append(ln)
            elif grouped_chunks and not re.search(
                r"(?i)^(Propriétaires|Poulains|Pouliches|Entraîneurs|Origines|Arrivée\s*:|Mutuel\s*:|Code des Courses|LES DIVERSES MENTIONS|Programme déposé|\d{1,2}(?:re|e|ème|º)\s+Course)",
                ln,
            ):
                grouped_chunks[-1] = f"{grouped_chunks[-1]} {ln}"
            else:
                grouped_chunks.append(ln)

        horses = []
        seen_nums = set()

        for ch in grouped_chunks:
            runner = _parse_runner_chunk(ch, distance)
            if runner and runner["num"] not in seen_nums:
                seen_nums.add(runner["num"])
                horses.append(runner)

        races_out.append({
            "track": track,
            "reunion": reunion,
            "race_code": race_code,
            "date": race_date,
            "distance": distance,
            "source_pdf": source_name,
            "horses": horses,
        })

    return races_out
