# Verification log — 17 December 2026
## Method
Generated eight fictional PDFs/scans with ReportLab/Pillow, with source values independently specified in `tests/invoices/ground_truth.json`. The same bytes were uploaded through FastAPI TestClient in filename order, processed by PyMuPDF/Tesseract and the local label parser, compared key-by-key to ground truth, and submitted to the real approval endpoint with confirmation and a note. SQLite was temporary. `verification_results.json` records actual extracted values, field differences, validation findings and status codes. The ground truth for incorrect-total fixture is what is printed, not a corrected amount.

These are **local OCR/rules results**, not Gemini accuracy evidence. Live model was not run because no API key was present. One separate test mocked the provider response to exercise request shape and Pydantic parsing. No claim of manual visual ground-truth inspection by the candidate or production accuracy.

| File | Printed truth / deliberate condition | Actual extraction error | Approval endpoint |
|---|---|---|---|
| 01-clean.pdf | Northbank NB-1042, GBP 120.00 | None across 8 header fields and line items | 200, approved after confirmation |
| 02-blurry.png | Elm Street ES-881, subtotal 100.00, tax 20.00, total 120.00 | Subtotal and total null; tax `20.0¢`; line items missing | 409, blocked; missing/invalid amounts and lines |
| 03-rotated.png | River Lane RL-510, GBP 120.00, 90° rotation | All 8 headers null; line items absent | 409, blocked; scan warning |
| 04-missing-number.pdf | Invoice number absent | None: null correct | 409, blocked due to required invoice number |
| 05-wrong-total.pdf | Printed total 125.00 but 100 + 20 = 120 | None: extraction reports the printed wrong total | 409, blocked arithmetic mismatch |
| 06-exact-copy.pdf | Exact byte copy of 01 | None | 409, blocked by SHA-256 |
| 07-reformatted.pdf | Same vendor/invoice number, different bytes | None | 409, blocked by business key |
| 08-multipage.pdf | Maple Works MW-220; two pages including delivery; total 156.00 | None | 200, approved after confirmation |

### Observed results
- 53/64 header fields exact (82.8%) including correctly absent invoice number. 6/8 documents have all header fields and line-item lists exactly matched, including both duplicates. 6/8 line-item lists exact. This tiny synthetic set includes one duplicate and one reformatted copy and is not representative.
- Both deliberately poor scans failed extraction; both were blocked. The rotated scan was separately corrected using ground truth in the API test; after save/recheck, initial approval without acknowledgement or note failed; with both, approval succeeded and approved JSON equaled ground truth.
- Six of eight approval attempts blocked (all six expected), two approved; no expected blocker was missed on this set. This is not proof of safety on untested cases.
- Possible duplicate test checked matching supplier/date/amount with changed invoice number; rejection and approval-order test verified rejected records do not block later valid copy, and approved records still block another upload.
- Invalid file rejected; original bytes round-tripped; stale revision rejected; finalized record immutable via review endpoint; pre-approval export blocked; arithmetic/date mismatch blocked.
- Automated suite: 8/8 tests passed. See `test_run.txt` for full output.
- TypeScript production build passed. Local server started successfully. Playwright browser smoke passed with 11 actual UI captures and no page errors (see browser_run.txt).
- The fallback parser fails on OCR/layout variation and has no rotation correction. A human-clerk transcription is necessary in the demo. Gemini accuracy, rate limits, latency, full UX coverage and production security remain to be evaluated.

## What would improve confidence?
Measure field-level exact/normalized accuracy, amount/date correctness, line item recall, duplicate recall and false alarms, and review false negatives against diverse supplier layouts and scans. Have a second clerk confirm ground truth. Test concurrency and independently verify any override/approval policy. Do not treat a text match or reconciled arithmetic as proof of content accuracy.

## Browser reproduction
Build the frontend, start the backend with a fresh temporary INVOICE_DB in local mode, install Playwright (`pip install playwright`, `python -m playwright install chromium`), then run `python tests/browser_demo.py`. Optional CHROMIUM_PATH overrides browser binary. The smoke script uses actual upload controls and server endpoints; screenshots are written into test-results. The included video was assembled from those captured frames with captions. It is not continuous screen footage.
