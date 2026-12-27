# Starr claims copilot

Reads claim documents, works out the payable amount with fixed rules, flags fraud and puts the claim in front of an officer.

- Live app: https://starr-claims.onrender.com
- Officer screen: https://starr-claims.onrender.com/officer
- Test hook: `POST /api/eval/claims`, then `GET` the returned `status_url`

## Test login
Any username. Password: officer123
(demo only, synthetic data). The queue is held in memory, so it is empty after a restart until a claim is submitted. The free instance can take a minute to wake.

## Setup
    pip install -r requirements.txt
Set the variables listed in `.env.example` in your shell (the app does not load a `.env` file), then:

    uvicorn api:app --port 8000

Rule tests: `python -m pytest -q` and `python m7_evals.py`.
Gold set: put `claims/` (run through a page renderer into `pages/`), `claims_index.json` and `gold_set_20.json` from the claims pack beside the code, then `python evals.py`. The page renderer script is not in this repo.

## Feature status
| Item | Status |
|---|---|
| M1 rollout plan | Short version in ROLLOUT.md |
| M2 ingestion | Partial: async queue, page types, extraction, retries. No upload screen |
| M3 adjudication | Rules done. Clause numbers cited by code; no LLM clause reasoning |
| M4 fraud | Four flags; duplicate detection is exact match and resets on redeploy |
| M5 workbench | Queue, source pages, override with reason, turnaround |
| M6 core integration | Login, retries, policy lookup. Decisions are not pushed or reconciled |
| M7 change request | Done |
| Audit trail | Local file, not persistent |

## Results
Gold set (20 claims): first run 9/20 decision, 10/20 amount; final 20/20 and 20/20 (within Rs 1). Fixes were made while looking at these claims, so expect lower on unseen ones. The last gold run was before the workbench change.

M7, 6 rule-level cases: 1/6 before, 6/6 after.

## M7 rollout
The admission date selects the rules, so claims admitted before 1 Jan 2027 keep the old amounts even if processed later.

## Assumptions
- `approve` when payable is at least 98% of billed (inferred from the gold set).
- ICU rent is capped but does not trigger proportionate deduction.

## Data
Not hosted in India and uses a free-tier model. Synthetic data only.

## AI usage log
| Tool | Used for |
|---|---|
| Claude | Wrote the code and documents; diagnosed errors |
| Me | Ran and tested it, reported failures, set up GitHub and Render |
| Gemini (in the app) | Reads claim pages; does not calculate money |
