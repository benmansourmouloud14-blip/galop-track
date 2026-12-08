                m_spd = re.match(r"^(\d{1,2})\s+(\d{2},\d{2})$", lines[h_idx + 2])
                rank_val = _clean_dash(m_spd.group(1) if m_spd else None)
                vmax_val = _clean_dash(m_spd.group(2) if m_spd else None)

                block_lines = lines[h_idx + 3 : end_idx]
                block_joined = " ".join(block_lines)

                avg_m = re.search(
                    r"(?:Vitesse moyenne|Moy\.?\s*vitesse)\s*[:\s|]*(\d{1,2},\d{2})",
                    block_joined,
                    re.IGNORECASE,
                )
                avg_spd = _clean_dash(avg_m.group(1) if avg_m else None)
                speed_val = avg_spd if avg_spd != "-" else vmax_val
