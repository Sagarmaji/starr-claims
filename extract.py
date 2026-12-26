import json, sys
from pathlib import Path
from google import genai
from google.genai import types

claim = sys.argv[1]
parts = []
for p in sorted((Path("pages") / claim).iterdir()):
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    parts += [f"File: {p.name}", types.Part.from_bytes(data=p.read_bytes(), mime_type=mime)]

parts.append("""These are pages of one health insurance claim. Return JSON with:
patient_name, age, admission_date and discharge_date (YYYY-MM-DD), diagnosis,
total_billed, discharge_summary_text,
pages: [{file, type: bill|discharge|prescription|id|other, patient_name}],
lines: [{desc, category: room|icu|nursing|doctor|surgeon|anaesthetist|ot|pharmacy|
implant|consumable|diagnostic|non_payable|other, amount, days, file}]
Copy what is printed, even if it looks wrong. Use null if unreadable.
Do not count a duplicated page twice.
Check the bill's "Room:" field. If it says ICU, the room rent line has category icu.""")

client = genai.Client()
reply = client.models.generate_content(
    model="gemini-3.5-flash-lite", contents=parts,
    config={"response_mime_type": "application/json"})

Path("extracted").mkdir(exist_ok=True)
data = json.loads(reply.text)
Path(f"extracted/{claim}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
print(json.dumps(data, indent=2))