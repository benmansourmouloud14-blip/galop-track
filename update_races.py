import json
from datetime import datetime, timezone

data = {
    "updated_at": datetime.now(timezone.utc).isoformat(),
    "races": []
}

with open("races.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("races.json generated successfully")

