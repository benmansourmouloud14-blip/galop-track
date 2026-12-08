import re
from pathlib import Path


def clean_or_dash(val) -> str:
    if val is None:
        return "-"
    s = re.sub(r"\s+", " ", str(val)).strip()
    return "-" if not s or s == "-." else s


def extract_jockey_from_line(line: str, horse_name: str) -> str:
    """
    يستخرج اسم الفارس فقط إذا ظهر صراحةً بعد اسم الحصان في السطر،
    وإلا يُرجع '-' دون أي تخمين أو تقريب.
    """
    idx = line.find(horse_name)
    if idx == -1:
        return "-"
    tail = line[idx + len(horse_name):].strip()
    # مثال: "B. Breton 74..." أو "Mme L. Neprasova..." أو "ML. Neprasova..."
    m_jock = re.match(
        r"^[\|\s\)\(Þ\*\~]*((?:Mme\s+|M\.?\s+)?[A-ZÀ-ÖØ-öø-ÿ]{1,4}\.?\s*[A-ZÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'\-]{1,25})",
        tail,
    )
    if m_jock:
        cand = clean_or_dash(m_jock.group(1))
        # استبعاد الكلمات التي ليست اسم فارس مثل الأوزان أو الأنواع أو المسافات
        if not re.fullmatch(r"\d+(?:,\d+)?\s*(?:kg|m)?", cand, re.IGNORECASE):
            return cand
    return "-"


def parse_race_from_pdf(pdf_path: Path) -> list[dict]:
    raw_text = extract_text_from_pdf(pdf_path)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    joined = "\n".join(lines)

    date_match = re.search(
        r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ]+\s+\d{4})\b",
        joined,
        re.IGNORECASE,
    )
    race_date = clean_or_dash(date_match.group(1) if date_match else None)

    reunion_match = re.search(r"\b(R\d{1,2})\b", joined, re.IGNORECASE)
    reunion = clean_or_dash(reunion_match.group(1).upper() if reunion_match else "R1")

    track = "-"
    for ln in lines[:12]:
        m_track = re.search(
            r"\b(PARISLONGCHAMP|CHANTILLY|SAINT-CLOUD|DEAUVILLE|FONTAINEBLEAU|MAISON-LAFFITTE|COMPIEGNE|COMPIÈGNE|LYON-PARILLY|LYON LA SOIE|TOULOUSE|BORDEAUX|MARSEILLE-BORELY|CAGNES-SUR-MER|ANGERS|NANTES|STRASBOURG|VICHY|CLAIREFONTAINE|ARGENTAN|KHEMISSET|ANFA|MEKNES|SETTAT)\b",
            ln,
            re.IGNORECASE,
        )
        if m_track:
            track = m_track.group(1).upper()
            break

    # تقسيم النص إلى مقاطع حسب رقم السباق (1re Course, 2e/2º Course, ...)
    course_splits = list(
        re.finditer(
            r"(?im)^(\d{1,2}(?:re|e|ème|º)\s+Course)\b",
            joined,
        )
    )

    sections = []
    if course_splits:
        for i, match in enumerate(course_splits):
            start = match.start()
            end = course_splits[i + 1].start() if i + 1 < len(course_splits) else len(joined)
            sections.append((match.group(1).strip(), joined[start:end]))
    else:
        sections.append((pdf_path.stem.upper(), joined))

    races_out = []

    for sec_label, sec_text in sections:
        sec_lines = [ln.strip() for ln in sec_text.splitlines() if ln.strip()]

        # عنوان السباق إن وُجد (مثل PRIX DOMINGO PEREA)
        prix_match = re.search(r"(?im)\b(PRIX\s+[A-ZÀ-ÖØ-öø-ÿ0-9'\-\s]{2,45}?)(?=\s*(?:\(|Steeple|Haies|Plat|Dist\.|\n|$))", sec_text)
        prix_title = clean_or_dash(prix_match.group(1) if prix_match else None)
        race_code = (
            f"{clean_or_dash(sec_label)} {prix_title}".strip()
            if prix_title != "-"
            else clean_or_dash(sec_label)
        )

        dist_match = re.search(r"\b(\d{3,4})\s*m\b", sec_text, re.IGNORECASE)
        distance = clean_or_dash(f"{dist_match.group(1)}m" if dist_match else None)

        horses = []
        seen_nums = set()

        for ln in sec_lines:
            # تجاهل أسطر الملاك أو الإحصائيات أو الشروط
            if re.search(r"(?i)\b(Propriétaires|Entraîneurs|Origines|Engts|Forf\.|Référence:|Arrivée:|Code des Courses|LES JEUX)\b", ln):
                continue

            # 1) سطر يحتوي على رقم واسم حصان بأحرف كبيرة (قد يتبعه فارس أو وزن أو أرقام)
            m_horse = re.search(
                r"(?:^|\|\s*|\s)(\d{1,2})\s+([A-ZÀ-ÖØ-öø-ÿ][A-ZÀ-ÖØ-öø-ÿ0-9\(\)\.'’\-]*(?:\s+[A-ZÀ-ÖØ-öø-ÿ0-9\(\)\.'’\-]+){0,4})",
                ln,
            )
            if not m_horse:
                continue

            h_num = clean_or_dash(m_horse.group(1))
            raw_horse = m_horse.group(2).strip()

            # إزالة الرموز المطبعية الملتصقة بالاسم فقط دون المساس باسم الحصان نفسه
            raw_horse = re.sub(r"[Þ\*~]+$", "", raw_horse).strip()
            # استبعاد الحالات التي يكون فيها الرقم متبوعاً بكلمة ليست اسم حصان
            if re.fullmatch(r"(?:COURSE|PARTANTS|PRIX|EUROS|MÈTRES|METRES)", raw_horse, re.IGNORECASE):
                continue

            h_name = clean_or_dash(raw_horse)
            num_int = int(h_num) if h_num.isdigit() else -1
            if num_int < 1 or num_int > 30 or h_name == "-" or h_num in seen_nums:
                continue

            seen_nums.add(h_num)
            jockey = extract_jockey_from_line(ln, raw_horse)

            horses.append({
                "horse_num": h_num,
                "num": h_num,
                "horse": h_name,
                "pds": "-",
                "jockey": jockey,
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

        races_out.append({
            "track": track,
            "reunion": reunion,
            "race_code": race_code,
            "date": race_date,
            "distance": distance,
            "source_pdf": pdf_path.name,
            "horses": horses,
        })

    return races_out
