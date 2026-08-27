# Submission

- Name: Candidate
- Submission date (YYYY-MM-DD): 2026-08-26
- Hours actually spent: [fill in]
- Repository / how to run it: `python3 accounting_api.py`, then `python3 -m src.main --invoices-dir take-home/invoices --api-url http://localhost:8080 --output report.json`

## 1. Understanding the request

The stated problem is slow manual entry, month-end overtime, and duplicate-payment risk. I set out to solve the narrower and safer problem: reduce manual entry through structured invoice extraction while preventing uncertain supplier identity, dates, tax classification, arithmetic, and duplicate identity from becoming accounting records. This prototype deliberately separates extraction from deterministic verification and routes unsafe cases to review.

## 2. What you would have asked the client

| What you wanted to ask | The assumption you made | Why |
|---|---|---|
| What should happen for an unknown supplier? | Do not post; report for manual onboarding/review. | The API accepts only master suppliers and inventing a code is unsafe. |
| Should duplicates be skipped or updated? | Skip the duplicate and preserve the existing record. | Historical accounting data should not be overwritten automatically. |
| Which confidence threshold allows posting? | Require exact name/alias and registration-number agreement plus passing arithmetic/date checks. | Similarity alone is not sufficient evidence for a financial write. |
| How should handwritten payment changes be handled? | Surface them for human review. | A note may change payment instructions even if invoice totals are valid. |
| What production volume and retention policy apply? | Estimate 1,000 invoices/month and treat raw extraction logs as sensitive. | A concrete baseline is needed for capacity/cost discussion and privacy controls. |

## 3. Scoping decisions

**What you built**

- The requested architecture under `src/` with extraction, normalization, matching, validation, API client, reporting, and a single CLI entrypoint.
- Reproducible fixture extraction for the supplied samples, plus an optional OpenAI vision path.
- Japanese/Reiwa date normalization, yen/negative amount handling, aliases, mixed tax codes, exact per-code floor tax recalculation, duplicate preflight, and API error reporting.
- JSON report and deterministic unit tests.

**What you left out, and why**

- A web review UI: the JSON review queue proves the workflow without adding frontend infrastructure.
- Persistent database and background workers: the sample is small and the supplied API is in-memory.
- General OCR implementation: image OCR dependencies and Japanese model quality are environment-specific; the optional vision path is isolated and invoice 09 is not fabricated.
- Automatic supplier onboarding: it requires a separate approval and master-data process.

## 4. Design and technology choices

The flow is `file -> extractor.py -> normalizer.py -> matcher.py -> validator.py -> api_client.py -> reporter.py`. Python and the standard library keep fixture mode portable and make the deterministic accounting rules easy to inspect. I chose a provider boundary so a vision LLM can be used without coupling business correctness to model output. I decided against template regex OCR, a web framework, LangChain, and fuzzy matching as an authorization mechanism because layouts vary and the assessment prioritizes safe integration over abstraction.

Fixture mode is explicitly a reproducible demonstration of the pipeline, not a claim that hardcoded values generalize to unseen invoices. The optional provider uses OpenAI’s vision-capable chat API when an API key is available; its response is schema-checked, then independently normalized and validated.

## 5. How you used AI, and how you checked it

**What you delegated to AI**

The optional provider delegates reading Japanese layout, line items, dates, tax rates, and handwritten annotations to a vision model. The model is instructed to return strict JSON and every line item.

**How you verified the output**

Python recalculates subtotal from lines, groups tax by `T10`/`T08`, applies floor rounding per group, and recalculates total. It validates real dates and due-date ordering, checks quantity × unit price where available, cross-checks supplier name/alias and registration number against `/partners`, and checks duplicates before posting. Printed totals are retained and compared; they are never trusted blindly.

**A case where the AI got it wrong**

No online model run was performed in this environment, so I do not claim an observed model error. The fixture path intentionally routes the image-only invoice 09 to review rather than presenting invented OCR output. In production I would record the raw model response, validation discrepancy, corrected value, and prompt/model version for each reviewed invoice, with sensitive data retention controls.

## 6. Integrating with the accounting system

| Invoice | Result | How you handled it |
|---|---|---|
| 01 | Registered | Exact supplier match and deterministic total validation. |
| 02 | Registered | Preserved all 26 lines and validated aggregate amounts. |
| 03 | Registered | Assigned T08/T10 per line and recalculated tax by code. |
| 04 | Registered | Normalized scanned-invoice date and amounts from fixture extraction. |
| 05 | Registered | Allowed null quantity/unit price where printed fields were blank. |
| 06 | Registered | Alias `ヤマダ製作所` mapped to P-1001 with registration-number agreement. |
| 07 | Duplicate | Preflight matched supplier and invoice number to invoice 01. |
| 08 | Review | Mixed-tax arithmetic passes, but handwritten payment-detail annotation requires human review. |
| 09 | Review | Image-only PDF requires vision OCR; no data was fabricated. |
| 10 | Failed | Supplier is absent from the partner master; no POST was made. |
| 11 | Registered | Converted Reiwa dates to ISO dates. |
| 12 | Registered | Preserved `△30,000` as a -30000 discount line. |

## 7. Cost, limits, and risk in production

- **Cost per invoice**: an estimate, not a measured figure; with a vision model, input image tokens plus roughly 500–1,500 JSON output tokens dominate. I would measure representative invoices and include retries, storage, and review labor before committing to a price.
- **Monthly cost at 1,000 invoices per month**: `1,000 × measured model cost` plus a small worker/runtime, encrypted storage, monitoring, and human-review cost. The review labor is likely larger than compute for ambiguous scans.
- **Processing time per invoice**: model latency plus PDF rendering/upload and API latency; multi-page invoices are slower. I would measure p50/p95 rather than promise a fixed value.
- **Where this breaks first**: poor scans/handwriting, new suppliers, large multi-page invoices, provider rate limits, and master-data drift.
- **How you would find out if something was registered incorrectly**: retain normalized payload and API response, reconcile extraction records to accounting records daily, sample auto-registered invoices for human recheck, alert on validation/review rates, and monitor duplicate/amount anomalies.

## 8. What you would do with another 8 hours

1. Build a review UI so accounting staff can correct and approve queued invoices.
2. Add encrypted SQLite/PostgreSQL audit storage with model/prompt/version and reconciliation state.
3. Add production OCR/provider evaluation across a labeled invoice set, including confidence calibration and supplier-master onboarding workflow.




you are a senior software engineer at google with great  knowledge in ai engineering. i have a job assessment on ocr. the instruction is in @take-home/TAKE_HOME.md file and i have researched and made a plane @INVOICE_INTAKE_PLAN.md , i used this to make the implementation of the codebase. then i have done some writing of @SUBMISSION.md file. which important for this assessment because in the instruction they said its important and they make the points distributed for each section , 

### Scoring
| Area | Points |
|---|---|
| Requirements and scoping | 30 |
| Design and technology choices | 20 |
| Implementation (does it run, verification of AI output, integration) | 30 |
| Production considerations (cost, limits, risk) | 10 |
| Communication (submission document, demo) | 10 |

so your task is to validate the codebase, then the submission.md file so that it should attempt in each area and should be great .
do you have any query about this or any thing need to clear from me?
