# Architecture

```mermaid
flowchart LR
  A[Test hook] --> Q[In-memory queue, 1 worker]
  Q --> P[Download and render pages]
  P --> L[Gemini: read fields and bill lines]
  S[SOAP core: GetPolicy] --> R
  L --> R[rules.py: amounts]
  R --> F[Fraud flags]
  F --> W[Officer workbench]
  F --> H[Status URL]
  W --> J[audit.jsonl]
```

## Data model
- Job: id, status (queued, processing, ready, failed), result.
- Record: submitted claim, extracted data (fields, pages, lines), decision, processing time, officer action.
- Audit entry: time, job, actor, action, details.
- seen_bills.json: bill fingerprint to claim id, for duplicates.

## Trade-offs
- The LLM reads, code calculates: amounts are repeatable and testable, but new clauses need code.
- One worker and memory storage: simple, but slow under load and lost on restart. A database and job queue come next.
- One model call per claim: cheaper, but a long claim could exceed limits.
- Source links point to the page, not a highlighted box.
- Free hosting and model: no cost, but no India residency and limited quota.
