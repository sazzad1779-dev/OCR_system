# Invoice Intake Automation

A reusable, class-based invoice processing system built for Japanese invoices. It combines deterministic accounting validation with configurable vision extraction through LangChain, LangGraph, and LiteLLM.

The application follows a safe processing rule: an invoice is registered only when supplier matching, dates, tax classification, line arithmetic, totals, and duplicate checks all pass. Uncertain invoices are returned to a review queue instead of being posted automatically.

## Capabilities

- PDF, JPEG, and PNG invoice preprocessing
- 300-DPI multi-page PDF rendering
- Japanese Gregorian, Reiwa, Heisei, and Showa date normalization
- Yen amount cleanup, including `△` negative discounts
- Per-line `T08` and `T10` tax classification
- Exact API-compatible subtotal, tax, and total recalculation
- Supplier legal-name, alias, fuzzy, and registration-number matching
- Duplicate preflight checks
- Configurable OpenAI and Gemini extraction through LiteLLM
- Deterministic offline fixture provider for testing and demonstrations
- LangGraph workflow orchestration
- Versioned FastAPI API for a future UI
- JSON reporting and human-review data

## Requirements

- Python 3.10 or newer
- The supplied accounting API for local integration testing
- Poppler when rendering PDFs through `pdf2image`

Install the application and development dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

For Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Fixture-mode domain tests do not require model credentials. LiteLLM and the HTTP API require the project dependencies above.

## Project structure

```text
src/invoice_intake/
├── domain/          Typed models, statuses, and pure calculations
├── extraction/      Fixture and LangChain/LiteLLM providers
├── pipeline/        Ports, class-based services, and LangGraph workflow
├── infrastructure/  Documents, accounting client, reporting, configuration
├── api/routes/v1/   Versioned UI-facing HTTP routes
└── cli.py           Command-line entrypoint

tests/               Unit, graph, API, and integration tests
take-home/invoices/  Sample invoice files
accounting_api.py    Supplied mock accounting API
```

## Quick start: CLI

Start the supplied accounting API in one terminal:

```bash
uv run  accounting_api.py
```

Run the fixture pipeline in another terminal:

```bash
python3 src/invoice_intake/cli.py \
  --invoices-dir take-home/invoices \
  --api-url http://localhost:8080 \
  --output report.json
```

The default provider is `fixture`, so this command does not call OpenAI or Gemini. The equivalent installed-package command is:

```bash
invoice-intake \
  --invoices-dir take-home/invoices \
  --api-url http://localhost:8080 \
  --output report.json
```

## CLI options

```text
--invoices-dir PATH   Input PDF/image directory
--api-url URL         Accounting API URL
--output PATH         JSON report output path
--provider MODE       fixture or litellm
--model MODEL         LiteLLM model identifier
--dry-run             Validate and build payloads without POSTing
```

Example dry run:

```bash
python3 src/invoice_intake/cli.py \
  --provider fixture \
  --dry-run \
  --invoices-dir take-home/invoices \
  --api-url http://localhost:8080 \
  --output report.json
```

## OpenAI and Gemini providers

The extraction provider is selected through LiteLLM model names. No business or validation code changes are required when switching providers.

OpenAI:

```bash
export LLM_PROVIDER=litellm
export LLM_MODEL=openai/gpt-4o-mini
export OPENAI_API_KEY="your-openai-key"
python3 src/invoice_intake/cli.py --provider litellm --model openai/gpt-4o-mini
```

Gemini:

```bash
export LLM_PROVIDER=litellm
export LLM_MODEL=gemini/gemini-2.0-flash
export GEMINI_API_KEY="your-gemini-key"
python3 src/invoice_intake/cli.py --provider litellm --model gemini/gemini-2.0-flash
```

Supported examples include:

```text
openai/gpt-4o-mini
openai/gpt-4o
gemini/gemini-2.0-flash
gemini/gemini-1.5-pro
```

The LiteLLM adapter requests structured output where supported and falls back to strict JSON parsing and schema validation. Model output is never authoritative for financial totals; deterministic validation runs before registration.

## Environment configuration

Copy the example configuration:

```bash
cp .env.example .env
```

Important settings:

```text
LLM_PROVIDER=fixture|litellm
LLM_MODEL=openai/gpt-4o-mini
LLM_TIMEOUT_SECONDS=60
LLM_MAX_RETRIES=2
ACCOUNTING_BASE_URL=http://localhost:8080
ACCOUNTING_API_KEY=demo-key-1234
EXTRACTION_PDF_DPI=300
API_ALLOWED_ORIGINS=http://localhost:3000
UPLOAD_MAX_MB=20
```

Never commit `.env` or provider credentials.

## Versioned API

The future UI can use the FastAPI application under `/api/v1`. There are **5 major API groups and 11 endpoints**.

| Group | Endpoints | Purpose |
|---|---:|---|
| Health | 1 | Readiness and provider/API status |
| Invoices | 4 | Upload, list, detail, and reprocess |
| Reviews | 4 | List, detail, approve, and reject |
| Partners | 1 | Supplier master data |
| Tax codes | 1 | Tax-code master data |

Routes:

```text
GET  /api/v1/health
POST /api/v1/invoices/upload
GET  /api/v1/invoices
GET  /api/v1/invoices/{invoice_id}
POST /api/v1/invoices/{invoice_id}/reprocess
GET  /api/v1/reviews
GET  /api/v1/reviews/{review_id}
POST /api/v1/reviews/{review_id}/approve
POST /api/v1/reviews/{review_id}/reject
GET  /api/v1/partners
GET  /api/v1/tax-codes
```

Start the application API after installing dependencies:

```bash
uvicorn invoice_intake.api.app:app --app-dir src --reload
```

OpenAPI documentation is available at `http://localhost:8000/docs`.

The API layer is an adapter over application services. It does not expose internal extraction, normalization, validation, or accounting implementation details as separate endpoints.

## Processing workflow

```text
Document
  -> preprocessing
  -> extraction provider
  -> normalization
  -> supplier matching
  -> deterministic validation
  -> duplicate check
  -> API payload construction
  -> accounting registration
  -> report/review result
```

LangGraph coordinates the stages. The domain calculation and validation services remain independent of LangChain, LangGraph, LiteLLM, HTTP, and framework code.

## Accounting safety rules

Before registration, the system verifies:

- Supplier exists and registration number is compatible
- Issue and due dates are valid and correctly ordered
- Every line has valid integer amounts and tax classification
- Subtotal equals the sum of line amounts
- Tax is calculated separately per tax code using floor rounding
- Total equals subtotal plus calculated tax
- Quantity × unit price is within the permitted rounding tolerance
- The `(partner_code, invoice_number)` pair is not already registered

The supplied accounting API remains unchanged. The normal pipeline never deletes records.

## Report output

The CLI writes `report.json` with summary counts:

```json
{
  "total": 12,
  "auto_registered": 8,
  "skipped_duplicate": 1,
  "failed": 1,
  "needs_review": 2
}
```

Each detail includes the source file, provider/model, confidence, supplier, invoice number, normalized dates, warnings, validation results, reason codes, suggested review data, and accounting ID when registered.

Statuses:

- `REGISTERED`: accepted by the accounting API
- `DUPLICATE`: already registered and skipped
- `REVIEW`: requires human verification
- `FAILED`: cannot be safely registered

## Resetting the mock API

Reset only when intentionally starting a fresh local demonstration:

```bash
curl -X DELETE \
  -H 'X-API-Key: demo-key-1234' \
  http://localhost:8080/invoices
```

## Testing

Run the test suite:

```bash
pytest
```

Compile-check the source:

```bash
python3 -m compileall src
```

Run without optional framework installation when testing only the original compatibility modules:

```bash
python3 -m unittest discover -s tests -v
```

Provider calls requiring OpenAI or Gemini credentials should remain opt-in and excluded from normal CI.

## Production considerations

The fixture provider is deterministic demonstration data, not a general OCR solution. Before unattended production registration, add persistent invoice/review storage, authentication and authorization, idempotency persistence, encrypted audit records, provider evaluation, confidence calibration, reconciliation, monitoring, retention controls, and an accounting review UI.
