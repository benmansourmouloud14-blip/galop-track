def parse_flexible_time_to_seconds(time_str):
    if not time_str:
        return None
    s = str(time_str).strip()
    s = re.sub(r"^\s*\d+\s*-\s*/\s*", "", s)

    # صيغة دقائق وثوانٍ وأجزاء: مثل 11'23"4 أو 11'37'5 أو 11'34"45
    m_three = re.search(r"(\d+)\s*'\s*(\d+)\s*['\"]\s*(\d+)", s)
    if m_three:
        mins = int(m_three.group(1))
        secs = int(m_three.group(2))
        frac_str = m_three.group(3)
        frac = int(frac_str) / (10 ** len(frac_str))
        return mins * 60 + secs + frac

    # صيغة ثوانٍ وأجزاء: مثل 35"80 أو 12"56'4
    m_two = re.search(r"(\d+)\s*\"\s*(\d+)(?:\s*['\"]\s*(\d+))?", s)
    if m_two:
        secs = int(m_two.group(1))
        frac_combined = m_two.group(2) + (m_two.group(3) or "")
        frac = int(frac_combined) / (10 ** len(frac_combined))
        return secs + frac

    # صيغة رقمية مباشرة
    m_num = re.search(r"(\d+(?:\.\d+)?)", s)
    if m_num:
        return float(m_num.group(1))

    return None
