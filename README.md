# InvoiceGuard AI: Pranathi Gumudala

## The problem, in my words
Council staff manually retype supplier invoices, risking errors and duplicate payments. A useful tool must make extraction reviewable, not merely return plausible JSON. InvoiceGuard is a single-clerk prototype: upload, compare source to editable fields, validate, detect duplicates, record a human decision, export approved data. It does not send payments.

## Questions I asked (and the answers), and questions I'd still ask
No customer interview was available; there are no claimed customer answers. See [Questions & Assumptions](docs/QUESTIONS_AND_ASSUMPTIONS.md) for prioritized questions covering mandatory fields, duplicate definitions, security, retention, approval authority and reconciliation rules.

## Assumptions I made
English GBP, one invoice per upload, up to 10 pages/10 MB, VAT-exclusive line items, 1p arithmetic tolerance, nonnegative invoice totals, fictional data, local single-clerk workflow. PO and credit note support are out of scope. Unknown or missing critical data blocks approval. Missing due date requires review, not automatic inference. No real supplier master or payment history is connected.

## What I built and how to run it
- React + TypeScript (Vite): queue, original preview, editable fields and line items, check findings, approval/rejection, JSON export and audit history.
- FastAPI/Pydantic: validates the shape of all requests and model output.
- Gemini multimodal structured extraction (optional server API key); PyMuPDF and Tesseract provide document text/OCR for evidence and a limited offline parser.
- SQLite: original bytes, SHA-256 fingerprint, extraction, decisions and before/after audit snapshots. Approval transaction re-evaluates checks even if the browser is bypassed.
- Deterministic Decimal arithmetic, ISO date validation, duplicate matching. No numerical AI confidence claim.

### Local setup
Prerequisites: Python 3.12, Node 22+, npm, Tesseract OCR executable installed (Ubuntu: `sudo apt-get install tesseract-ocr`; macOS: `brew install tesseract`; Windows: install Tesseract and put it on PATH).
From repo root:
```sh
python -m venv .venv
source .venv/bin/activate # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000. Upload files from `tests/invoices/`. With no key, local OCR/rules mode is clearly labeled and supports only the sample-style labels and pipe-delimited line items. It is not a general AI invoice parser.

For Gemini mode, set a server environment variable before starting Uvicorn:
```sh
export GEMINI_API_KEY="YOUR_KEY"
export GEMINI_MODEL="gemini-2.5-flash"
export EXTRACTION_MODE="gemini"
```
PowerShell: `$env:GEMINI_API_KEY="YOUR_KEY"`. Choose a supported model for your account. See [Google Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output). Never commit a key. The app does not automatically load .env; set variables through the shell or hosting environment. Gemini errors fail closed instead of silently using the offline parser.

Development: run Uvicorn as above and `cd frontend && npm run dev`; Vite proxies /api to port 8000.

Docker: `docker build -t invoiceguard .` then `docker run --rm -p 8000:8000 -v invoiceguard-data:/app/data invoiceguard`. Add `-e GEMINI_API_KEY` after setting it in your shell for Gemini mode.

### Workflow and architecture
```
Upload PDF/PNG/JPEG -> size/type/page checks -> PDF text or Tesseract OCR
                             |              optional Gemini document + JSON schema
                             v
               Pydantic Invoice + printed/OCR text
                             |
                SQLite record and SHA-256 digest
                             |
           Decimal/date/required fields/duplicate checks
                             |
             Clerk compares original; edits and rechecks
                             |
           Server confirms revision, checks and acknowledgement
                             |
                   Approve / reject + audit
                             |
                      Approved JSON only
```
Duplicate candidates: identical SHA-256; normalized supplier + invoice number; normalized supplier + date + exact total (possible duplicate, requires note). Prior active records take precedence, and all approved records are considered. Rejected records do not block a later legitimate invoice. This does not prevent duplicates outside the local DB or detect all vendor aliases. A text match only means the normalized value appears somewhere in source text; it is not proof of correct association. A clerk must verify every value.

### Run tests
```sh
python tests/make_fixtures.py
VERIFICATION_OUTPUT=docs/verification_results.json python -m unittest discover -s tests -v
cd frontend && npm run build
```
For PowerShell set `$env:VERIFICATION_OUTPUT="docs/verification_results.json"` first. Do not regenerate fixtures if comparing existing checked-in bytes. Tests use temporary SQLite, force local extraction, and do not need a key. See [verification log](docs/VERIFICATION_LOG.md) and raw [results](docs/verification_results.json).

## How I used AI tools
See [AI usage](docs/AI_USAGE.md). Coding assistance is acknowledged; actual execution results are separated from mocked provider checks. The model is not trusted to authorize anything.

## What I'd do next with more time
Council discovery and security review, real approved ground truth with representative invoices, measure critical-field recall and duplicate false negatives, integrate vendor master and payment-system history, use stable supplier IDs, access controls/segregation of duties, immutable audit, retention policy, secure file storage, background jobs and rate limits, formal accessibility review. Add OCR layout evidence, rotation handling, more tax/discount formats and resilient model retry/timeout handling.

## Known limitations
- Demo has no authentication, role separation, CSRF controls or rate limiting. Bind to localhost; never expose it to untrusted users or real data.
- Original files and extracts persist in SQLite (including potentially personal information); no deletion UI or retention controls. Delete demo DB to reset, while stopped. Default: data/invoices.db. Do not delete a production record this way.
- No live Gemini credentials tested. Local parser intentionally limited; rotated/blurry examples fail visibly. PDF pages with some text but embedded scanned areas may evade OCR.
- Text evidence uses normalization and substring matching, which can be false positives; OCR can be wrong, and model output may be incorrect or influenced by document content.
- Totals may reconcile despite a wrong vendor/date or consistently wrong line values. All fields must be manually compared. Warnings and possible duplicates can be acknowledged with notes; hard blockers cannot.
- Unsupported taxable discounts, tax inclusive rates, multi-invoice packets, credit notes, international currencies and handwritten invoices require manual processes.
- SQLite stores originals and is unsuitable for multi-instance deployment or ephemeral host storage. Audit is not tamper resistant. No vendor alias matching or bank/PO verification.
- Uploaded files are parsed by libraries that need patching and sandboxing before production; no malware scanner. File and page caps do not guarantee protection against resource exhaustion.

## Demo / deployment
Watch the [3:24 captioned walkthrough](docs/InvoiceGuard_AI_Demo.mp4), assembled from 11 real browser screenshots taken during the scripted workflow (not continuous footage; no voiceover). See the [review screenshot](docs/review_screenshot.png) and [deployment notes](docs/DEPLOYMENT.md) and [demo walkthrough](docs/DEMO_SCRIPT.md). The included Dockerfile and render.yaml prepare a free-host deployment, subject to provider account and current plan eligibility. Do not publish this unauthenticated prototype with real documents. Live hosting must be verified before claiming a URL.
