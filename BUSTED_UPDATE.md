# BUSTED AI and footer update

Based on the last delivered Render-ready OAuth ZIP. Authentication, Render configuration, animated login background, and other sections retain their existing implementation.

## Install
For an existing checkout, use the update-only ZIP: extract into the actual Git repository root, replacing the listed files and retaining your existing `.env`. No new packages or environment variables are required beyond the existing requirements. Do not commit `.env`, `.secret_key`, databases or database sidecar files. The full ZIP contains only the original placeholder `.env`, not your local credentials.

Run `python -m unittest test_busted_checks_unit -v` for offline regression checks. Restart `python app.py` locally or commit the source files and deploy the latest commit on Render. Test an actual file using your configured AI key.

## Scope and correctness
- CSV and Excel arithmetic checks are deterministic; incomplete inputs are inconclusive. Arithmetic compares explicit quantity, unit-price and total fields only when no adjustment columns are present. Totals only compare selected additive columns. Negative or unusual values are review flags, not confirmed fraud.
- Excel arithmetic covers the first worksheet, explicitly disclosed. Formula caches may be stale. XLSX corrections edit a copy and preserve other sheets and formula cells, but recalculation in Excel may be necessary. Legacy XLS analysis requires xlrd and has no automatic correction; save as XLSX first.
- Text verification selects up to three public factual claims from a bounded, distributed text sample. It extracts claims with document quotes, concurrently retrieves actual public sources using the existing network guard, and requests a batch evidence judgment. Missing sources and ungrounded quotes yield inconclusive results. Source support is not proof of correctness or authenticity. No guarantee of verifying all claims. Text or image review uses third-party AI, with a notice in the UI; do not upload confidential documents. Scanned PDFs may need OCR externally.
- Table inputs: up to 50,000 rows, 250 columns and 2 million cells. Office archive expansion capped at 100 MB. PDF cap 300 pages. Image cap 4 MB. Reports retain at most 5 per user and 24 in memory overall; reupload after eviction/restart.
- The shared footer now says Built with Python · Flask · AI · Data Analytics · Intelligent Automation.

## Validation performed
- 14/14 offline engine tests passed, with mocked external AI and sources.
- Local 50,000-row synthetic table check: median 0.044 seconds over three runs; excludes parsing, upload, network and server overhead. Not a Render benchmark.
- Isolated handler tests (not full Flask HTTP tests): demo, CSV correction, report, XLSX correction preserving a second sheet/formula, DOCX table extraction and blank PDF.
- Python and JavaScript syntax checks passed; existing Electron URL-policy tests passed (15 cases).
- Full Flask integration could not run because Flask/Werkzeug and LangGraph are unavailable and package installation failed. Chromium navigation was blocked by environment policy. Live Groq, search providers, OAuth and actual Render performance were not verified.
