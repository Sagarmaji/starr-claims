import json, sys
from datetime import date
sys.path.insert(0, "starr")
from rules import adjudicate
from core import call

NON_PAYABLE = ("admission kit", "toiletr", "attendant", "documentation",
               "glove", "telephone", "cosmetic")

def num(x):
    return float(str(x).replace(",", ""))

claim = sys.argv[1]
d = json.load(open(f"extracted/{claim}.json", encoding="utf-8"))
if isinstance(d, list):
    d = d[0]

for item in d["lines"]:
    item["amount"] = num(item["amount"])
    if item["days"]:
        item["days"] = num(item["days"])

# drop a bill that appears in two files
files = {}
for item in d["lines"]:
    files.setdefault(item["file"], []).append(item)
seen, unique = [], []
for group in files.values():
    key = sorted((i["desc"].lower(), i["amount"]) for i in group)
    if key not in seen:
        seen.append(key)
        unique += group
d["lines"] = unique

adm = date.fromisoformat(d["admission_date"])
dis = date.fromisoformat(d["discharge_date"])

for line in d["lines"]:
    if any(word in line["desc"].lower() for word in NON_PAYABLE):
        line["category"] = "non_payable"
    if line["category"] in ("room", "icu") and not line["days"]:
        line["days"] = max((dis - adm).days, 1)

index = json.load(open("claims_index.json"))
number = next(c["policy_number"] for c in index if c["claim_id"] == claim)
p = call("GetPolicy", PolicyNumber=number)
plan = next(k for k in ("smart", "family", "senior") if k in p["Plan"].lower())

result = adjudicate({
    "plan": plan, "age": int(p["Age"]), "sum_insured": float(p["SumInsured"]),
    "policy_start": date.fromisoformat(p["FirstPolicyStartDate"][:10]),
    "admission": adm, "discharge": dis, "diagnosis": d["diagnosis"],
    "summary": d["discharge_summary_text"] or "", "network": True, "lines": d["lines"]})

decision, reason = result["decision"], result["reason"]
if d["total_billed"] and abs(sum(i["amount"] for i in d["lines"]) - num(d["total_billed"])) > 1:
    decision, reason = "query", "Total does not match line items (clause 7.4)"
print(decision, result["payable_amount"], reason)