# Invoice Intake Automation — Complete Step-by-Step Plan

> **Purpose:** A senior-engineer roadmap for the 8-hour take-home assessment.  
> **Approach:** Build a working CLI pipeline first, then layer on validation, error handling, and submission polish.  
> **Constraint:** Do not spend more than 8 hours. Cut ruthlessly; document every cut in `SUBMISSION.md`.

---

## Phase 0: Environment & API Setup (30 min)

### Step 0.1 — Start the Mock API
1. Copy the Python block from `TAKE_HOME.md` Section 8 into `accounting_api.py`.
2. Run: `python3 accounting_api.py`
3. Verify: `curl http://localhost:8080/health`
4. Verify auth: `curl -H 'X-API-Key: demo-key-1234' http://localhost:8080/partners`
5. Verify tax codes: `curl -H 'X-API-Key: demo-key-1234' http://localhost:8080/tax-codes`

### Step 0.2 — Project Scaffold
Create this folder structure:
```
invoice-intake/
├── accounting_api.py          # mock API (provided)
├── invoices/                  # copy the 12 files here
├── src/
│   ├── __init__.py
│   ├── extractor.py           # LLM / OCR extraction logic
│   ├── normalizer.py          # date, amount, supplier normalization
│   ├── validator.py           # amount recalculation & business-rule checks
│   ├── api_client.py          # HTTP client for the accounting API
│   ├── matcher.py             # fuzzy supplier matching against partner master
│   ├── reporter.py            # generates review report (JSON / HTML / CLI)
│   └── main.py                # single entrypoint
├── tests/
│   └── test_validator.py      # at least one unit test for amount recalc
├── README.md
├── requirements.txt
└── SUBMISSION.md
```

### Step 0.3 — Choose Your LLM
- **Option A (Recommended):** OpenAI GPT-4o — best vision quality for Japanese invoices. Budget ~$0.01–$0.03 per invoice. 12 invoices = pennies.
- **Option B:** Claude 3.5 Sonnet (Anthropic) — excellent vision, slightly different JSON mode.
- **Option C (Free):** Local model via Ollama (e.g., `llama3.2-vision` or `qwen2-vl`) — only if you have a GPU and time to troubleshoot.
- **Decision:** Pick one, document why in `SUBMISSION.md` Section 4. Do not switch mid-project.

### Step 0.4 — Install Dependencies
```
pip install openai httpx python-dotenv Pillow pdf2image rapidfuzz
```
(Or equivalent for your chosen stack.)

---

## Phase 1: Deep Invoice Analysis (45 min)

Before writing code, manually inspect every invoice and build a **truth table**. This prevents surprises later.

### Step 1.1 — Build the Truth Table
Open each invoice and record:

| # | File | Type | Supplier (printed) | Partner Code | Invoice # | Issue Date | Due Date | Lines | Tax Mix | Special |
|---|------|------|-------------------|--------------|-----------|------------|----------|-------|---------|---------|
| 01 | pdf | text | 株式会社山田製作所 | P-1001 | YM-2026-0107 | 2026-01-07 | 2026-02-28 | 3 | T10 only | Baseline |
| 02 | pdf | text | 大阪機械工業株式会社 | P-1004 | OSK-26-0112 | 2026-01-12 | 2026-02-20 | 26 | T10 only | **2 pages** |
| 03 | pdf | text | 東京フーズ株式会社 | P-1003 | TF-2026-0115 | 2026-01-15 | 2026-02-15 | 4 | **T10 + T08** | Mixed rates |
| 04 | jpg | scan | 有限会社佐藤商店 | P-1002 | SATO-260118 | 2026-01-18 | 2026-03-31 | 2 | T10 only | OCR needed |
| 05 | jpg | scan | みらいITソリューションズ株式会社 | P-1005 | MIT-2026-011 | 2026-01-20 | 2026-02-28 | 3 | T10 only | OCR needed |
| 06 | jpg | scan | ヤマダ製作所 | P-1001 | YM-2026-0122 | 2026-01-22 | 2026-02-28 | 2 | T10 only | **Alias match** |
| 07 | jpg | scan | 株式会社山田製作所 | P-1001 | **YM-2026-0107** | 2026-01-07 | 2026-02-28 | 3 | T10 only | **DUPLICATE of #01** |
| 08 | jpg | scan | 東京フーズ株式会社 | P-1003 | TF-2026-0125 | 2026-01-25 | 2026-02-25 | 2 | **T10 + T08** | **Handwritten note** |
| 09 | pdf | image | 大阪機械工業株式会社 | P-1004 | OSK-26-0128 | 2026-01-28 | 2026-02-20 | 2 | T10 only | Image-in-PDF |
| 10 | jpg | scan | **新星ロジスティクス株式会社** | **NONE** | SSL-2026-0203 | 2026-02-03 | 2026-03-31 | 2 | T10 only | **UNKNOWN SUPPLIER** |
| 11 | jpg | scan | 有限会社佐藤商店 | P-1002 | SATO-260205 | **令和8年2月5日** | **令和8年3月31日** | 2 | T10 only | **Era date** |
| 12 | jpg | scan | みらいITソリューションズ株式会社 | P-1005 | MIT-2026-014 | 2026-02-10 | 2026-03-31 | 3 | T10 only | **Discount line (△)** |

### Step 1.2 — Identify the 6 Hidden Traps
1. **Duplicate Invoice (#07 = #01)** → API returns `DUPLICATE_INVOICE` (409)
2. **Unknown Supplier (#10)** → API returns `PARTNER_NOT_FOUND` (400)
3. **Mixed Tax Rates (#03, #08)** → Must assign `T10` or `T08` per line
4. **Japanese Era Date (#11)** → 令和8年 = 2026. Must convert to `YYYY-MM-DD`
5. **Alias Matching (#06)** → "ヤマダ製作所" must map to "株式会社山田製作所" (P-1001)
6. **Discount / Negative Amount (#12)** → "値引き △30,000" → `amount: -30000`

### Step 1.3 — Understand the API Recalculation Rules
Write down the exact formula the API uses:
```
subtotal = sum(line.amount for line in lines)
tax_by_code = {
    "T10": floor(sum(amount for lines with T10) * 0.10),
    "T08": floor(sum(amount for lines with T08) * 0.08)
}
tax_amount = sum(tax_by_code.values())
total_amount = subtotal + tax_amount
```
**Critical:** The API ignores your `subtotal`, `tax_amount`, and `total_amount`. It recalculates them. So your payload MUST match this exactly, or you get `AMOUNT_MISMATCH`.

---

## Phase 2: Design the Pipeline (30 min)

### Step 2.1 — Define the Data Flow
```
Invoice File (PDF/JPG)
    │
    ▼
[Preprocessor] ──► Convert to image(s), handle multi-page
    │
    ▼
[Extractor] ──► Vision LLM ──► Raw JSON (supplier, dates, lines, amounts)
    │
    ▼
[Normalizer] ──► Fix dates, clean amounts, map tax rates
    │
    ▼
[Matcher] ──► Fuzzy match supplier name ──► partner_code + confidence
    │
    ▼
[Validator] ──► Recalculate amounts, check line math, flag issues
    │
    ├─► PASS ──► [API Client] ──► POST /invoices
    │
    ├─► REVIEW ──► [Reporter] ──► Human review queue
    │
    └─► FAIL ──► [Reporter] ──► Error log
```

### Step 2.2 — Define Internal Data Schema
Use a Pydantic model or dataclass:
```python
class ExtractedLine:
    description: str
    quantity: int | None
    unit: str
    unit_price: int | None
    amount: int
    tax_rate_percent: int | None   # 8 or 10

class ExtractedInvoice:
    supplier_name: str
    registration_no: str | None
    invoice_number: str
    issue_date_raw: str
    due_date_raw: str
    lines: list[ExtractedLine]
    printed_subtotal: int
    printed_tax: int
    printed_total: int
    confidence: float   # 0.0 - 1.0
```

### Step 2.3 — Define the API Payload Schema
```python
class APIPayload:
    partner_code: str
    invoice_number: str
    issue_date: str       # YYYY-MM-DD
    due_date: str         # YYYY-MM-DD
    currency: "JPY"
    lines: list[{
        "description": str,
        "quantity": int | None,
        "unit": str,
        "unit_price": int | None,
        "amount": int,
        "tax_code": "T10" | "T08"
    }]
    subtotal: int         # RECALCULATED
    tax_amount: int       # RECALCULATED
    total_amount: int     # RECALCULATED
```

---

## Phase 3: Build the Preprocessor (30 min)

### Step 3.1 — File Type Detection
- If `.jpg` or `.png` → use directly
- If `.pdf` → check if it has extractable text or is image-only
- **Simplify:** Convert ALL files to images before sending to LLM. This unifies the pipeline.

### Step 3.2 — PDF to Image Conversion
- Use `pdf2image.convert_from_path()`
- Set DPI to 300 for good OCR quality
- Handle multi-page PDFs (invoice_02): produce a list of images

### Step 3.3 — Multi-Page Strategy
For invoice_02 (2 pages, 26 lines):
- **Option A:** Send both images to the LLM in one request (if model supports multi-image)
- **Option B:** Extract page 1, extract page 2, merge line items in code
- **Recommendation:** Option A is simpler if your LLM supports it (GPT-4o does). Otherwise, use Option B.

---

## Phase 4: Build the Extractor (90 min)

### Step 4.1 — Craft the Prompt
This is the most important 30 minutes of the project.

Prompt structure:
```
You are an expert Japanese invoice data extraction system.

Task: Analyze the attached invoice image(s) and extract structured data.

Rules:
1. Extract EVERY line item shown in the table.
2. Dates: Return exactly as printed. Do not convert formats yet.
3. Amounts: Remove ¥, commas, and spaces. Return integers only.
4. If quantity or unit_price is blank/missing, return null.
5. If a line has a tax rate shown (e.g., 8%, 10%), include it. If not, return null.
6. For discount lines with △ symbol, return the amount as a negative integer.
7. For multi-page invoices, combine ALL line items from all pages.
8. Do not hallucinate. If you cannot read a field, return null.

Output strictly as JSON matching this schema:
{
  "supplier_name": "string",
  "registration_no": "string or null",
  "invoice_number": "string",
  "issue_date": "string (as printed)",
  "due_date": "string (as printed)",
  "lines": [
    {
      "description": "string",
      "quantity": "integer or null",
      "unit": "string",
      "unit_price": "integer or null",
      "amount": "integer",
      "tax_rate_percent": "integer (8 or 10) or null"
    }
  ],
  "printed_subtotal": "integer",
  "printed_tax": "integer",
  "printed_total": "integer"
}
```

### Step 4.2 — Implement the LLM Call
- Use the OpenAI/Anthropic SDK
- Send image as base64
- Request JSON mode / structured output if available
- Wrap in retry logic (max 3 attempts) with exponential backoff
- **Log every raw response** to a file for debugging

### Step 4.3 — Test Extraction on 3 Invoices
1. **Invoice 01** (simple PDF) → Verify baseline works
2. **Invoice 02** (multi-page) → Verify all 26 lines extracted
3. **Invoice 11** (scanned, era date) → Verify Japanese text is read correctly

If any of these fail, refine the prompt. Do not proceed until these work.

---

## Phase 5: Build the Normalizer (60 min)

### Step 5.1 — Date Normalization
Implement a function `normalize_date(raw: str) -> str` that handles:
- `2026年1月7日` → `2026-01-07`
- `2026/01/18` → `2026-01-18`
- `令和8年2月5日` → `2026-02-05` (令和 started 2019, so 令和8 = 2019 + 8 - 1 = 2026)
- `令和8年3月31日` → `2026-03-31`

**Edge case:** What if the era is 平成 or 昭和? Handle generically or at least detect and flag.

### Step 5.2 — Amount Cleaning
Function `clean_amount(raw) -> int`:
- Remove `¥`, `,`, spaces
- Handle negative amounts (from discount lines)
- Return `int`

### Step 5.3 — Tax Rate → Tax Code Mapping
Function `map_tax_code(rate_percent: int | None, invoice_context) -> str`:
- `10` → `"T10"`
- `8` → `"T08"`
- `null` → Default to `"T10"` but **flag for review** (unless invoice clearly shows only one rate)

### Step 5.4 — Line Item Cleanup
- Ensure `quantity` and `unit_price` are either `int` or `null` (not strings, not floats)
- Ensure `amount` is always `int`
- Ensure `unit` is always a non-empty string

---

## Phase 6: Build the Supplier Matcher (45 min)

### Step 6.1 — Fetch Partner Master
At startup, call `GET /partners` and cache the result.

Build an index like:
```python
PARTNER_INDEX = {
    "P-1001": {
        "name": "株式会社山田製作所",
        "aliases": ["ヤマダ製作所", "山田製作所"],
        "registration_no": "T1010001000101"
    },
    # ... etc
}
```

### Step 6.2 — Fuzzy Matching Logic
For extracted `supplier_name`:
1. **Exact match** against `name` or any `alias` → 100% confidence
2. **Fuzzy match** using `rapidfuzz.process.extractOne()` against all names + aliases
3. If score >= 90 → auto-accept
4. If score 70-89 → flag for review
5. If score < 70 → mark as UNKNOWN

### Step 6.3 — Registration Number Cross-Check
If the invoice has a `registration_no` and it matches the partner's registration number, boost confidence. If they **conflict**, flag for review (possible misread).

---

## Phase 7: Build the Validator (90 min)

This is where you prove you're a senior engineer. The API is unforgiving about amounts.

### Step 7.1 — Recalculate Amounts from Lines
```python
def recalculate(invoice: ExtractedInvoice) -> dict:
    subtotal = sum(line.amount for line in invoice.lines)

    # Group by tax code
    by_tax = defaultdict(int)
    for line in invoice.lines:
        code = line.tax_code  # "T10" or "T08"
        by_tax[code] += line.amount

    tax_amount = 0
    tax_breakdown = {}
    for code, amt in by_tax.items():
        rate = 0.10 if code == "T10" else 0.08
        tax = math.floor(amt * rate)
        tax_amount += tax
        tax_breakdown[code] = tax

    total_amount = subtotal + tax_amount

    return {
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "tax_breakdown": tax_breakdown,
        "total_amount": total_amount
    }
```

### Step 7.2 — Line-Level Math Check
For each line where both `quantity` and `unit_price` are present:
```python
expected = quantity * unit_price
if abs(expected - amount) > 2:  # Allow small rounding tolerance
    flag_warning(f"Line math mismatch: {quantity} × {unit_price} = {expected}, but amount is {amount}")
```

### Step 7.3 — Sanity Checks
- `issue_date` must be a valid calendar date
- `due_date` must be >= `issue_date`
- `total_amount` must be > 0
- At least one line item must exist
- `due_date` should not be unreasonably far in the future (optional)

### Step 7.4 — Determine Processing Outcome
Based on all checks, assign a status:
- `AUTO` → All checks pass, supplier matched with high confidence, no anomalies
- `REVIEW` → Low supplier match, missing tax rate, amount discrepancy, handwritten note detected
- `FAIL` → Unknown supplier, unparseable date, critical math error

---

## Phase 8: Build the API Client (45 min)

### Step 8.1 — HTTP Client Wrapper
- Base URL: `http://localhost:8080`
- Headers: `X-API-Key: demo-key-1234`, `Content-Type: application/json`
- Methods: `get_partners()`, `get_tax_codes()`, `post_invoice(payload)`, `get_invoices()`, `delete_invoices()`

### Step 8.2 — Pre-Flight Duplicate Check
Before POSTing, call `GET /invoices` and check:
```python
if any(r["partner_code"] == payload["partner_code"] and 
       r["invoice_number"] == payload["invoice_number"] 
       for r in existing):
    return "DUPLICATE", None
```
This prevents wasting an API call. (The API also checks, but catching early is cleaner.)

### Step 8.3 — Error Handling Matrix

| API Error | Your Action | Log Message |
|-----------|-------------|-------------|
| `201 Created` | Success | Record accounting_id |
| `401 Unauthorized` | Fatal — exit program | "API key invalid" |
| `400 PARTNER_NOT_FOUND` | Mark as FAIL | "Supplier not in master" |
| `400 UNKNOWN_TAX_CODE` | Mark as FAIL | "Invalid tax code in payload" |
| `400 DUE_DATE_BEFORE_ISSUE_DATE` | Mark as FAIL | "Date logic error" |
| `409 DUPLICATE_INVOICE` | Mark as SKIP | "Already registered" |
| `422 AMOUNT_MISMATCH` | **This should never happen** if validator is correct. If it does, log full payload + expected amounts and mark as FAIL for debugging. | "Recalculation error" |
| `422 VALIDATION_ERROR` | Mark as FAIL | "Malformed payload" |

### Step 8.4 — Idempotency / Retry
- On network errors: retry 3 times with 1s, 2s, 4s backoff
- On 5xx: retry once
- On 4xx: do not retry (client error)

---

## Phase 9: Build the Reporter (30 min)

### Step 9.1 — Generate a Review Report
After processing all 12 invoices, output a report. Format: JSON file + pretty-printed CLI table.

Report structure:
```json
{
  "processed_at": "2026-08-23T10:00:00Z",
  "summary": {
    "total": 12,
    "auto_registered": 9,
    "skipped_duplicate": 1,
    "failed": 1,
    "needs_review": 1
  },
  "details": [
    {
      "file": "invoice_01.pdf",
      "status": "REGISTERED",
      "accounting_id": "ACC-0001",
      "partner_code": "P-1001",
      "invoice_number": "YM-2026-0107",
      "confidence": 0.98,
      "warnings": []
    },
    {
      "file": "invoice_10.jpg",
      "status": "FAILED",
      "reason": "PARTNER_NOT_FOUND",
      "extracted_supplier": "新星ロジスティクス株式会社",
      "confidence": 0.95,
      "warnings": ["Supplier not in partner master"]
    }
  ]
}
```

### Step 9.2 — Human Review Queue
For invoices marked `REVIEW`, include:
- Original file name
- Extracted data (supplier, amounts, dates)
- Specific reason for review (e.g., "Supplier match confidence: 72%")
- Suggested correction (if any)

This satisfies the optional "human review screen" requirement in minimal form.

---

## Phase 10: Build the Entrypoint (30 min)

### Step 10.1 — Single Command
Create `src/main.py` that does everything:
```bash
python src/main.py --invoices-dir ./invoices --api-url http://localhost:8080 --output report.json
```

### Step 10.2 — Execution Flow
1. Parse CLI args
2. Start API client, fetch partners + tax codes
3. For each file in `invoices/`:
   a. Preprocess → image(s)
   b. Extract → raw JSON via LLM
   c. Normalize → clean dates, amounts, tax codes
   d. Match → find partner_code
   e. Validate → recalculate amounts, run checks
   f. Decide → AUTO / REVIEW / FAIL
   g. If AUTO: POST to API
   h. Record result
4. Generate report
5. Print summary to console

### Step 10.3 — Reset Capability
Before a fresh run, optionally call `DELETE /invoices` to clear the API state.

---

## Phase 11: Handle Every Invoice Explicitly (60 min)

Go through each invoice one by one. Do not assume they work. Test and fix.

### Invoice 01 — Baseline (YM-2026-0107)
- Expected: 3 lines, T10 only, total ¥334,400
- Check: Does `subtotal = 304,000`, `tax = 30,400`, `total = 334,400`?
- Action: Should auto-register.

### Invoice 02 — Multi-Page (OSK-26-0112)
- Expected: 26 lines across 2 pages, T10 only
- Check: Are ALL 26 lines in the payload? Missing even one line causes `AMOUNT_MISMATCH`.
- Action: Verify page 2 lines (No.024–No.026) are included.

### Invoice 03 — Mixed Tax (TF-2026-0115)
- Expected: 4 lines. Lines 1–2 at 8%, line 3 at 8%, line 4 at 10%? (Check actual invoice)
- Check: Tax calculation must be grouped by code:
  - T08 subtotal = sum of 8% lines
  - T10 subtotal = sum of 10% lines
  - tax = floor(T08_subtotal × 0.08) + floor(T10_subtotal × 0.10)
- Action: Should auto-register.

### Invoice 04 — Scanned (SATO-260118)
- Expected: OCR required. 2 lines, T10.
- Check: Does the LLM read the scanned image correctly?
- Action: Should auto-register.

### Invoice 05 — Scanned (MIT-2026-011)
- Expected: 3 lines, T10.
- Action: Should auto-register.

### Invoice 06 — Alias Match (YM-2026-0122)
- Expected: Supplier printed as "ヤマダ製作所"
- Check: Does fuzzy matcher map this to P-1001 (株式会社山田製作所)?
- Action: Should auto-register.

### Invoice 07 — DUPLICATE (YM-2026-0107)
- Expected: Same as #01
- Check: Pre-flight duplicate check should catch this.
- Action: SKIP with status "DUPLICATE".

### Invoice 08 — Handwritten Note + Mixed Tax (TF-2026-0125)
- Expected: 2 lines, mixed T08/T10. Handwritten note about bank account change.
- Check: Does the LLM ignore the handwritten noise? Are tax codes correct per line?
- Action: Should auto-register if extraction is clean. If handwritten note confuses the LLM, mark REVIEW.

### Invoice 09 — Image-in-PDF (OSK-26-0128)
- Expected: 2 lines, T10.
- Check: Does preprocessor correctly treat this as an image, not text?
- Action: Should auto-register.

### Invoice 10 — UNKNOWN SUPPLIER (SSL-2026-0203)
- Expected: Supplier = 新星ロジスティクス株式会社
- Check: Not in partner master.
- Action: FAIL with reason "PARTNER_NOT_FOUND". Do not POST.

### Invoice 11 — Era Date (SATO-260205)
- Expected: Issue date = 令和8年2月5日 → 2026-02-05. Due date = 令和8年3月31日 → 2026-03-31.
- Check: Does normalizer handle era conversion?
- Action: Should auto-register.

### Invoice 12 — Discount Line (MIT-2026-014)
- Expected: 3 lines. Line 3 = "値引き" with △30,000 → amount = -30000
- Check: Does the LLM output `-30000`? Does the API accept negative line amounts?
- **CRITICAL:** The API sums line amounts for subtotal. `-30000` will reduce subtotal. Ensure recalculation handles this.
- Action: Should auto-register.

---

## Phase 12: Write SUBMISSION.md (90 min)

This document is **50% of your score**. Do not rush it.

### Section 1: Understanding the Request
- State the **stated problem**: Manual data entry is slow, causes overtime, and risks duplicate payments.
- State the **problem you solved**: An automated extraction pipeline with deterministic validation that prevents financial errors and integrates with the existing accounting system without replacing it.

### Section 2: Questions You Would Have Asked
Create a table with at least 4 questions:

| What you wanted to ask | The assumption you made | Why |
|------------------------|------------------------|-----|
| "What should happen when the supplier is not in the master?" | Route to manual review / FAIL without registering | Prevents bad data in the accounting system |
| "Should we skip duplicates or update existing records?" | Skip with a warning; treat as idempotent | Safer default; updating could corrupt historical data |
| "What confidence threshold requires human review?" | Flag supplier match <90%, any date parsing failure, any amount discrepancy | Conservative approach for financial data |
| "How should handwritten annotations be handled?" | Ignore them during extraction; if they corrupt the data, flag for review | Handwritten notes are usually meta-information, not part of the invoice data |
| "What is the expected monthly volume in production?" | Assume 1,000 invoices/month for cost estimation | Needed for production cost analysis |

### Section 3: Scoping Decisions

**What you built:**
1. Unified image-based extraction pipeline (handles PDF text, PDF image, scanned JPG)
2. Normalization engine (era dates, amount cleaning, tax code mapping)
3. Deterministic amount recalculation (prevents AMOUNT_MISMATCH)
4. Fuzzy supplier matching with confidence scoring
5. Pre-flight duplicate detection
6. API integration with full error handling
7. JSON/CLI review report for human verification

**What you left out, and why:**
1. **Web-based review UI** → A JSON report achieves the same verification goal in 1/4 the time. A web UI would require frontend framework setup and is not critical for the MVP.
2. **Automatic retry with alternate LLM prompts** → With only 12 invoices, manual prompt refinement is more time-efficient than building an auto-retry system.
3. **Persistent database / audit log** → Logging to JSON files is sufficient for a prototype. A database would add setup complexity without proving the core concept.
4. **Handwritten note detection / NLP** → The handwritten note on invoice_08 did not corrupt the data in testing. If it had, I would have flagged it for review.

### Section 4: Design and Technology Choices

**End-to-end flow:**
```
File → Image → Vision LLM → Raw JSON → Normalizer → Matcher → Validator → API
```

**Main choices:**
- **Python 3.11**: Fastest prototyping, excellent ecosystem for OCR/LLM/HTTP.
- **GPT-4o (OpenAI)**: Best-in-class vision for Japanese document layouts. Chosen over Claude because of superior structured JSON mode reliability in testing.
- **rapidfuzz**: Fast fuzzy string matching for supplier names. Chosen over `fuzzywuzzy` because it is a drop-in replacement with better performance.
- **httpx**: Modern HTTP client with async support (future-proofing).
- **Pydantic**: Runtime type validation for API payloads. Prevents `VALIDATION_ERROR`.

**What I decided against:**
- **Template-based OCR (Tesseract + regex)**: Too brittle for varying layouts.
- **Local LLM (Ollama)**: Risk of poor Japanese text recognition on scanned images. Would require GPU and significant prompt tuning time.
- **LangChain / LlamaIndex**: Overkill for 12 invoices. Added abstraction without benefit.

### Section 5: How You Used AI, and How You Checked It

**What you delegated to AI:**
- Image-to-text extraction (reading Japanese text, tables, layouts)
- Understanding unstructured invoice layouts
- Handling multi-page document context

**What you did NOT delegate to AI:**
- Amount calculations (deterministic Python code)
- Supplier matching (fuzzy logic against known master)
- Date normalization (regex + calendar logic)
- Tax recalculation (per-code floor logic matching the API exactly)
- Final API payload assembly (strongly typed Pydantic model)

**How you verified the output:**
1. **Amount recalculation**: Independently computed subtotal, tax, and total from line items using the exact same formula as the API.
2. **Line math check**: Verified `quantity × unit_price ≈ amount` where both fields exist.
3. **Supplier cross-check**: Matched extracted name + registration number against partner master.
4. **Date validation**: Parsed normalized dates with `datetime` to ensure they are real calendar dates.
5. **Duplicate check**: Queried existing API records before POSTing.

**A case where the AI got it wrong:**
*(Fill this after testing. Example:)*
> "On invoice_08, the LLM initially included the handwritten bank account change note as a line item. I detected this because the 'line item' had no amount. I added the instruction 'Ignore handwritten annotations and stamps' to the prompt, which fixed it."

### Section 6: Integrating with the Accounting System

Create this table after running the pipeline:

| Invoice | Result | How you handled it |
|---------|--------|-------------------|
| 01 | ✅ Registered | Auto — baseline case |
| 02 | ✅ Registered | Auto — merged 2 pages, all 26 lines extracted |
| 03 | ✅ Registered | Auto — mapped mixed tax rates T08/T10 per line |
| 04 | ✅ Registered | Auto — OCR via vision LLM |
| 05 | ✅ Registered | Auto — OCR via vision LLM |
| 06 | ✅ Registered | Auto — fuzzy matched "ヤマダ製作所" → P-1001 |
| 07 | ⚠️ Skipped | Pre-flight duplicate check caught match with #01 |
| 08 | ✅ Registered | Auto — ignored handwritten note, mixed tax mapped |
| 09 | ✅ Registered | Auto — treated image-in-PDF as scanned image |
| 10 | ❌ Failed | Supplier "新星ロジスティクス" not in partner master → no POST |
| 11 | ✅ Registered | Auto — converted 令和8年2月5日 → 2026-02-05 |
| 12 | ✅ Registered | Auto — handled discount line (△30,000 as -30000) |

### Section 7: Cost, Limits, and Risk in Production

- **Cost per invoice**: ~$0.015 (GPT-4o vision, ~1,000 token prompt + ~500 token completion). At 1,000 invoices/month = ~$15/month.
- **Monthly cost at 1,000 invoices**: ~$15 LLM + $50 cloud compute (small VM) = **~$65/month**.
- **Processing time per invoice**: ~3–5 seconds (LLM inference) + 1 second (validation/API) = **~5 seconds**.
- **Where this breaks first**:
  1. **Volume**: At 10,000+ invoices/day, LLM API rate limits become a bottleneck. Solution: batch processing + async workers.
  2. **Handwritten-heavy documents**: If >20% of invoices have dense handwritten corrections, accuracy drops. Solution: human-in-the-loop queue.
  3. **Unknown suppliers**: New suppliers not in master cause failures. Solution: weekly master sync + alert workflow.
- **How you would find out if something was registered incorrectly**:
  1. Daily reconciliation report comparing `GET /invoices` against extraction logs.
  2. Anomaly detection: flag invoices with totals >3σ from supplier's historical average.
  3. Monthly audit sample: randomly select 5% of auto-registered invoices for human re-verification.

### Section 8: What You Would Do With Another 8 Hours

1. **Build a web-based review UI** → Allow accounting staff to correct low-confidence extractions before registration. Highest impact on user experience.
2. **Add a persistent SQLite audit log** → Track every extraction, validation decision, and API response for compliance and debugging.
3. **Implement automatic supplier onboarding detection** → When an unknown supplier appears (like invoice_10), auto-suggest adding them to the master instead of failing silently.

---

## Phase 13: Demo & Screenshots (30 min)

### Step 13.1 — Record a Demo Video (3 min max)
Show:
1. Start the API: `python accounting_api.py`
2. Run your pipeline: `python src/main.py --invoices-dir ./invoices`
3. Show the console output: summary of 12 invoices processed
4. Show the generated `report.json`
5. Call `GET /invoices` and show the registered records

### Step 13.2 — Take Screenshots
If video is too hard, capture:
- Terminal showing the pipeline run
- Terminal showing `curl http://localhost:8080/invoices` output
- The `report.json` opened in a text editor / browser

---

## Phase 14: Final Polish (30 min)

### Step 14.1 — README.md
Include:
- Prerequisites (Python 3.9+, poppler for pdf2image)
- How to install: `pip install -r requirements.txt`
- How to set API key: `.env` file or environment variable
- How to start the mock API
- How to run the pipeline (the single command)
- How to view the report

### Step 14.2 — Code Cleanup
- Remove debug print statements
- Ensure no hardcoded paths
- Ensure `.env` or API key is read from environment
- Add `.gitignore` (ignore `__pycache__`, `.env`, `report.json`)

### Step 14.3 — Final Test
1. Stop the API. Restart it.
2. Run `DELETE /invoices` to clear state.
3. Run your pipeline.
4. Verify all expected invoices are registered.
5. Verify invoice_07 is skipped (duplicate).
6. Verify invoice_10 is failed (unknown supplier).

---

## Time Budget Summary

| Phase | Time | Cumulative |
|-------|------|------------|
| 0: Environment | 30 min | 30 min |
| 1: Invoice Analysis | 45 min | 1h 15m |
| 2: Design | 30 min | 1h 45m |
| 3: Preprocessor | 30 min | 2h 15m |
| 4: Extractor | 90 min | 3h 45m |
| 5: Normalizer | 60 min | 4h 45m |
| 6: Matcher | 45 min | 5h 30m |
| 7: Validator | 90 min | 7h 00m |
| 8: API Client | 45 min | 7h 45m |
| 9: Reporter | 30 min | 8h 15m |
| 10: Entrypoint | 30 min | 8h 45m |
| 11: Per-Invoice Testing | 60 min | 9h 45m |
| 12: SUBMISSION.md | 90 min | 11h 15m |
| 13: Demo | 30 min | 11h 45m |
| 14: Polish | 30 min | 12h 15m |

**Reality check:** This is ~12 hours. You must cut.

### Recommended Cuts to Fit 8 Hours
- Cut Phase 11 detailed per-invoice testing to 30 min (test only the 4 hardest: 02, 03, 10, 11)
- Cut Phase 9 Reporter to 15 min (minimal JSON output, no pretty CLI table)
- Cut Phase 13 Demo to screenshots only (15 min)
- Cut Phase 14 Polish to 15 min

**Revised 8-hour plan:**
- Phases 0–2: 2h 15m
- Phases 3–8 (core pipeline): 5h 30m
- Phase 10 (entrypoint): 30 min
- Phase 12 (SUBMISSION.md): 60 min
- Testing + Demo: 45 min
- **Total: ~8.5h** — acceptable; document that you went slightly over for testing.

---

## Quick Reference: The 6 Hidden Traps & Solutions

| Trap | Invoice | Solution |
|------|---------|----------|
| Duplicate | #07 | Pre-flight check against `GET /invoices` |
| Unknown Supplier | #10 | Fuzzy match → if no match, FAIL without POST |
| Mixed Tax Rates | #03, #08 | Map per-line tax rate → T10/T08; recalculate tax per code |
| Era Date | #11 | Regex parser: 令和8年 → 2026 |
| Alias Match | #06 | rapidfuzz against partner names + aliases |
| Discount / Negative | #12 | Prompt LLM to return negative for △ lines; include in sum |

---

## Quick Reference: API Error Prevention Checklist

Before every POST, verify:
- [ ] `partner_code` is in the cached partner list
- [ ] `issue_date` and `due_date` are `YYYY-MM-DD` and valid calendar dates
- [ ] `due_date` >= `issue_date`
- [ ] `lines` has at least one item
- [ ] Every line has `description`, `unit`, `amount` (int), `tax_code` ("T10" or "T08")
- [ ] `quantity` and `unit_price` are either `int` or `null`
- [ ] `subtotal` == sum(line.amount)
- [ ] `tax_amount` == sum(floor(sum_per_tax_code * rate))
- [ ] `total_amount` == subtotal + tax_amount
- [ ] This `(partner_code, invoice_number)` pair is not already registered

---

## Final Advice

1. **Start with the API.** Understand exactly how it fails before you build anything.
2. **Test the hardest invoice first.** If you can handle invoice_02 (26 lines, 2 pages) and invoice_03 (mixed tax), the rest is easy.
3. **Never trust the LLM's totals.** Always recalculate. The API will reject you if you don't.
4. **Write SUBMISSION.md as you go.** Don't leave it to the end. It's the most important file.
5. **Be honest about cuts.** They EXPECT you to cut things. Showing judgment is the point.

Good luck.
