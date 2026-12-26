import json, subprocess, sys, time
from pathlib import Path

gold = json.load(open("gold_set_20.json"))
right_decision = right_amount = 0

for g in gold:
    c = g["claim_id"]
    if not Path(f"extracted/{c}.json").exists():
        subprocess.run([sys.executable, "extract.py", c], capture_output=True)
        time.sleep(10)  # stay under the free-tier rate limit
    r = subprocess.run([sys.executable, "run.py", c], capture_output=True, text=True)
    if r.returncode:
        print(c, "ERROR", (r.stderr.strip().splitlines() or ["?"])[-1])
        continue
    decision, amount = r.stdout.strip().splitlines()[-1].split()[:2]
    d_ok = decision == g["decision"]
    a_ok = abs(int(amount) - g["payable_amount"]) <= 1
    right_decision += d_ok
    right_amount += a_ok
    print(c, "OK " if d_ok and a_ok else "BAD", decision, amount,
          "| expected", g["decision"], g["payable_amount"])

print(f"decision {right_decision}/{len(gold)}, amount {right_amount}/{len(gold)}")