from datetime import date, timedelta
from rules import adjudicate

def case(plan, age, lines, adm=date(2027,1,5), days=0, network=True, diagnosis="Pneumonia"):
    return {"plan": plan, "age": age, "sum_insured": 500000, "policy_start": date(2020,1,1),
            "admission": adm, "discharge": adm + timedelta(days), "diagnosis": diagnosis,
            "network": network,
            "lines": [{"desc": c, "category": c, "amount": a, "days": 1} for c, a in lines]}

CASES = [
 ("day-care, no room cap", case("family", 40, [("room",8000),("pharmacy",10000)]), 18000),
 ("non-network", case("family", 40, [("pharmacy",40000)], days=3, network=False), 34000),
 ("non-network, 30% cap", case("senior", 70, [("pharmacy",50000)], days=3, network=False), 35000),
 ("both: cataract", case("smart", 65, [("surgeon",60000)], network=False, diagnosis="Cataract"), 30000),
 ("both: dialysis", case("family", 50, [("room",9000),("nursing",2000),("pharmacy",9000)],
                         network=False, diagnosis="Dialysis"), 17000),
 ("before cut-off", case("family", 40, [("pharmacy",10000)], adm=date(2026,12,31), network=False), 10000),
]

before = after = 0
for name, c, expected in CASES:
    stay = c["discharge"] - c["admission"]
    old = adjudicate({**c, "admission": date(2026,11,1), "discharge": date(2026,11,1) + stay})
    new = adjudicate(c)
    before += old["payable_amount"] == expected
    after += new["payable_amount"] == expected
    print(name, "| before", old["payable_amount"], "| after", new["payable_amount"], "| expected", expected)
print(f"before {before}/{len(CASES)}, after {after}/{len(CASES)}")