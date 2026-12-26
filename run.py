import json, re, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, "starr")
from rules import adjudicate
from core import call

NON_PAYABLE = ("admission kit", "toiletr", "attendant", "documentation",
               "glove", "telephone", "cosmetic")

def num(x):
    return float(str(x).replace(",", ""))

def clean_name(n):
    return " ".join(re.sub(r"\b(mr|mrs|ms|dr|shri|smt)\b|[^a-z ]", " ", n.lower()).split())

def decide(d, claim_id, policy_number, network=True):
    if isinstance(d, list):
        d = d[0]
    for i in d["lines"]:
        i["amount"] = num(i["amount"])
        i["days"] = num(i["days"]) if i["days"] else None
    files = {}
    for i in d["lines"]:
        files.setdefault(i["file"], []).append(i)
    seen, lines = [], []
    for group in files.values():
        key = sorted((i["desc"].lower(), i["amount"]) for i in group)
        if key not in seen:
            seen.append(key)
            lines += group
    total = num(d["total_billed"]) if d["total_billed"] else sum(i["amount"] for i in lines)
    fields = {k: d[k] for k in ("patient_name", "admission_date", "discharge_date", "diagnosis")}
    fields["total_billed"] = total
    out = {"decision": "query", "payable_amount": 0, "fields": fields,
           "fraud_flags": [], "claim_type": "inpatient", "reason": "Dates unreadable"}
    try:
        adm = date.fromisoformat(d["admission_date"])
        dis = date.fromisoformat(d["discharge_date"])
    except (TypeError, ValueError):
        return out
    for i in lines:
        if any(w in i["desc"].lower() for w in NON_PAYABLE):
            i["category"] = "non_payable"
        if i["category"] in ("room", "icu") and not i["days"]:
            i["days"] = max((dis - adm).days, 1)

    p = call("GetPolicy", PolicyNumber=policy_number)
    plan = next(k for k in ("smart", "family", "senior") if k in p["Plan"].lower())
    r = adjudicate({
        "plan": plan, "age": int(p["Age"]), "sum_insured": float(p["SumInsured"]),
        "policy_start": date.fromisoformat(p["FirstPolicyStartDate"][:10]),
        "admission": adm, "discharge": dis, "diagnosis": d["diagnosis"] or "",
        "summary": d["discharge_summary_text"] or "", "network": network, "lines": lines})

    flags = []
    if dis < adm:
        flags.append("impossible_dates")
    if abs(sum(i["amount"] for i in lines) - total) > 1:
        flags.append("total_mismatch")
    names = {clean_name(x["patient_name"]) for x in d["pages"] if x.get("patient_name")}
    names.add(clean_name(p["MemberName"]))
    age = re.search(r"\d+", str(d.get("age") or ""))
    if len(names) > 1 or (age and abs(int(age.group()) - int(p["Age"])) > 1):
        flags.append("name_age_mismatch")
    store = Path("seen_bills.json")
    bills = json.loads(store.read_text()) if store.exists() else {}
    key = json.dumps([clean_name(d["patient_name"] or ""), str(adm), total,
                      sorted(i["amount"] for i in lines)])
    if bills.setdefault(key, claim_id) != claim_id:
        flags.append("duplicate_bill")
    store.write_text(json.dumps(bills))

    out.update(decision="query" if flags else r["decision"], fraud_flags=flags,
               payable_amount=r["payable_amount"], claim_type=r["claim_type"],
               reason="; ".join([r["reason"], *flags]))
    return out

if __name__ == "__main__":
    claim = sys.argv[1]
    d = json.load(open(f"extracted/{claim}.json", encoding="utf-8"))
    index = json.load(open("claims_index.json"))
    number = next(c["policy_number"] for c in index if c["claim_id"] == claim)
    out = decide(d, claim, number)
    print(out["decision"], out["payable_amount"], out["reason"])