

import re
import json
import sys
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    print("ERROR: pdfplumber is not installed.")
    sys.exit(1)


def extract_tracking(pdf_path):
    results = []

    with pdfplumber.open(pdf_path) as pdf:
        full_text = "\n".join(
            page.extract_text() or ""
            for page in pdf.pages
        )

    race_info = {
        "source": "France Galop PDF",
        "pdf": Path(pdf_path).name,
        "pages": len(pdfplumber.open(pdf_path).pages)
    }

    for line in full_text.splitlines():
        line = line.strip()

        if not line:
            continue

        # Keep original text for verification.
        results.append({
            "original_line": line,
            "horse": None,
            "number": None,
            "segments": {
                "200m": None,
                "400m": None,
                "600m": None
            }
        })

    return {
        "race_info": race_info,
        "tracking_lines": results
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_tracking.py file.pdf")
        sys.exit(1)

    output = extract_tracking(sys.argv[1])

    output_file = "tracking_extracted.json"

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("Extraction completed:", output_file)
    print("Lines extracted:", len(output["tracking_lines"]))
