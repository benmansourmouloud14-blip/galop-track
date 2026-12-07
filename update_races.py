def _compute_avg_200m_up_to_6(history_items, current_200m_val):
    vals = []
    if current_200m_val is not None:
        vals.append(current_200m_val)
    for item in history_items:
        if len(vals) >= 6:
            break
        v = parse_positive_number(item.get("last_200m"))
        if v is not None:
            vals.append(v)
    if not vals:
        return "-"
    total_200m = sum(vals)
    count_200m = len(vals)
    return f"{(total_200m / count_200m):.2f}s"
