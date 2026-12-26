# Starr claims copilot

## How it works
Upload -> queue -> OCR/vision model (reads) -> rules.py (decides money) -> fraud checks
-> officer workbench -> SOAP adapter -> audit log.

The LLM only **reads** documents and finds clause text. Code does all amounts, dates, limits and
co-pay, so an officer can trace every rupee to a line and a clause, then to a source page.

## Run what exists
    pip install pytest
    python -m pytest -q

## Build order (each step ends with something you can test)
1. Extraction (M2): render PDF pages to images; ask a vision model for JSON per page:
   page type, patient, age, dates, diagnosis, lines {desc, category, amount, days}, page number.
   Score field accuracy against the 20 gold claims.
2. Core adapter (M6): Python `zeep`; log in, re-log in on expiry, retry with backoff,
   one idempotency key per claim decision. Gets plan, age, sum insured, policy start.
3. Connect to rules.py (M3), then score decision and payable amount on the gold set.
4. Fraud (M4): file and bill-number hashes across claims; date order; sum of lines vs total;
   name and age across documents. Any flag makes the decision `query`.
5. API: FastAPI with the exact test hook behind an env flag, a job table and a worker.
   Result includes `claim_type`.
6. Workbench (M5): queue, claim view beside the page image, claim type, network toggle
   when unknown, override with a required reason.
7. Docs (M1, G1, G2): pilot with 5 officers (shadow mode first), metrics (turnaround,
   override rate, payable error), risks, India-only hosting including the model endpoint.

## Rolling out M7 without breaking queued claims
- The rule version is chosen by admission date, not upload or processing time.
- Claims admitted before 1 Jan 2027 keep today's amounts, even if processed later.
- Deploy before the cut-off; do not recompute decisions already pushed to the core.
- Store the rule version with each decision in the audit log (to build).

## Assumptions to confirm with Starr
- `approve` when payable is at least 98% of billed (inferred from the gold set).
- ICU rent is capped but does not trigger proportionate deduction.
- Unknown network after the cut-off: no 15% applied, sent to an officer.

## Still required for M7
Add 5+ end-to-end eval cases (day-care, non-network, both) and record before/after numbers here.
The unit tests are not a substitute.

## Gold set results (20 claims)
| Version | Decision | Amount (within Rs 1) |
|---|---|---|
| First run | 9/20 | 10/20 |
| Data cleaning, SOAP retry, total check | 19/20 | 17/20 |
| ICU detection, duplicate bill removal | 20/20 | 20/20 |

## M7 evals (6 new rule-level cases, run with python m7_evals.py)
Before the change: 1/6. After: 6/6.
These test the rules engine only, not document reading.

## Deployment
Live test hook: https://starr-claims.onrender.com/api/eval/claims
Verified on the live app with CLM001: approve, 51300.
Limits: free instance sleeps when idle and job statuses are held in memory.
This demo is not hosted in India and uses a free-tier model, so it is for
synthetic data only.
