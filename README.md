# LexiSource

**A local, citation-first research assistant for Indian IT and data protection law. Current candidate: `0.3.0-rc1`.**

LexiSource helps you find relevant passages in a supplied collection of Indian Acts and Rules, inspect the original wording and PDF pages, and keep useful passages together in a printable research thread. It is designed to make source checking easier: each result points back to a passage in an indexed PDF.

> **Research aid, not legal advice.** LexiSource retrieves and quotes source text. It does not interpret the law, determine whether a provision is current, or replace review of the official source and advice from a qualified lawyer.

## What you can do

- Browse four supplied legal PDFs in a searchable library with a section and rule tree.
- Search using both exact legal terms and meaning-based similarity.
- Open the retrieved passage with its document, verified section or rule label, and one-based physical PDF page citation.
- Ask a question and receive relevant source excerpts, or a refusal with the closest indexed sections when the evidence score is below the configured threshold.
- Create local research threads, save the question and working notes, pin or remove passages, and print the thread or save it as a PDF.
- Sign in to the local single-user workspace and review citation accuracy and refusal metrics on the evaluation dashboard.
- Run repeatable source, index, and retrieval checks from the command line.

## Sources included

The indexed corpus contains the PDFs under `corpus/`:

| Source | Supplied version information |
|---|---|
| Digital Personal Data Protection Act, 2023 | 2023 enactment PDF |
| Information Technology Act, 2000 | Supplied PDF; its metadata date is 2018, and currentness has not been established |
| Digital Personal Data Protection Rules, 2025 | Supplied 2025 Gazette PDF |
| Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules | Supplied PDF states it is updated as at 10 February 2026 and includes a 26 February 2026 corrigendum |

LexiSource treats PDF text as the wording and citation authority. Structured XML files are used only as supporting section metadata for the two Acts, not as legal text. The source files are included for this project; review the relevant official publication before relying on a result.

## Why this approach

- **Traceable results:** citations are built from indexed document, section, and physical page records. The application checks those records before returning a citation.
- **Two kinds of retrieval:** BM25 finds matching terms; a local sentence-embedding model helps find related wording. Reciprocal rank fusion combines their ranked results.
- **Source wording stays visible:** search returns the extracted source passage. `/ask` selects source sentences and attaches citations rather than generating a legal conclusion.
- **A clear refusal path:** low-scoring questions receive a refusal and the nearest indexed passages to review.
- **Local and reproducible:** the API, library, SQLite database, and research threads run on your machine. The embedding model is downloaded during the first ingestion and then loaded from the local cache; there is no external LLM API call at query time.
- **Research stays organized:** threads keep a question, notes, and pinned source passages together for later review or printing.

## How it works

```mermaid
flowchart LR
    PDFs[Supplied legal PDFs] --> Extract[PyMuPDF page extraction]
    Extract --> Chunk[Section-aware chunks with page lineage]
    Chunk --> Store[(SQLite index)]
    Chunk --> Vectors[Local sentence embeddings]
    Vectors --> Store
    Query[Search question] --> Hybrid[BM25 + semantic ranks]
    Store --> Hybrid
    Hybrid --> Verify[Verify document, provision and PDF pages]
    Verify --> UI[Library and cited results]
    Verify --> Ask[Extractive answer or refusal]
    UI --> Thread[Research threads and pinned passages]
    Ask --> Thread
```

Ingestion stores each physical PDF page, then splits text at verified legal section or rule boundaries where possible. Each chunk keeps its provision label and page list. Search computes keyword and semantic rankings and combines them with reciprocal rank fusion. The citation layer verifies the referenced chunk, document, section or rule record, and physical PDF pages before displaying a citation.

## Technology stack

| Part | Technology | Role |
|---|---|---|
| Language and environment | Python 3.12, `uv` | Dependency management and repeatable commands; `uv` is the preferred workflow for this project |
| Web service | FastAPI, Uvicorn, Pydantic | Browser pages, JSON API, request validation, and local server |
| Browser UI | Jinja2 templates, HTML, CSS, vanilla JavaScript | Library tree, search, thread editor, and printable note |
| PDF extraction | PyMuPDF | Extract text page by page and preserve physical PDF page identity |
| Database | SQLite, SQLAlchemy | Persist documents, pages, chunks, embeddings, research threads, and pins |
| Keyword retrieval | `rank-bm25` | Rank passages by lexical overlap |
| Semantic retrieval | Sentence Transformers, `all-MiniLM-L6-v2` | Create local embeddings to rank passages by semantic similarity |
| Ranking combination | Reciprocal rank fusion | Combine BM25 and semantic ranks without mixing their raw score scales |
| Code quality | Ruff | Lint and format checks |

The runtime does not require a hosted database, vector database, or generative AI API. A network connection is needed for the initial Python dependency setup and first embedding-model download unless those dependencies and model weights are already cached.

## Quick start on Windows

### Requirements

- Windows PowerShell
- Python 3.12
- [`uv`](https://docs.astral.sh/uv/)
- Enough disk space for Python dependencies and the local embedding model

### Configure login (optional custom credentials)

The installer generates an admin username, password, and session secret if they are not already configured. To choose your own values before installing, copy the example and edit the `LEXISOURCE_` entries:

```powershell
Copy-Item .env.example .env
notepad .env
```

Uncomment and set `LEXISOURCE_USERNAME`, a private `LEXISOURCE_PASSWORD` of at least 12 characters, and a random `LEXISOURCE_SESSION_SECRET` of at least 32 characters. The username may contain letters, numbers, `.`, `_`, `@`, and `-`. Leave the example lines commented if you want the installer to generate credentials. The generated password is shown once in the terminal; the signing secret is kept in `.env` and is not printed. Set `LEXISOURCE_COOKIE_SECURE=true` only when using HTTPS. Leave it false for the default local HTTP address.

### Install and build the local index

Clone the public repository, then move into it:

```powershell
git clone https://github.com/Vivacity5X/LexiSource.git
cd LexiSource
```

From the repository folder, run the installer:

```powershell
.\install.ps1
```

The installer uses `uv` to install dependencies, configures local login credentials, audits the included PDFs, builds the index if the local database is absent, validates the corpus, generates evaluation data, and runs the test and lint checks. If a database already exists, it validates that index and reuses it; if the existing index is invalid, the installer stops instead of overwriting it. Install `uv` first if it is not available in PowerShell. The first ingestion downloads `sentence-transformers/all-MiniLM-L6-v2` if it is not already cached. This can take a while because the Python dependencies and model weights are downloaded.

On first setup, the installer creates a local username and a random password, then prints them in the terminal. Save the password. It is stored in the Git-ignored `.env` file. If credentials were already configured, the installer does not print the existing password. The created SQLite index is stored at `storage/legal_research.sqlite3` and is also ignored by Git. If you change a source PDF or the chunking logic, back up any research threads first, then rebuild the index with `uv run python scripts\ingest.py` and regenerate evaluation data.

### Start the app

```powershell
uv run uvicorn app.main:app --reload
```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/), sign in with the local credentials from setup, and use the library. Open [http://127.0.0.1:8000/evaluation](http://127.0.0.1:8000/evaluation) to review evaluation metrics. The API reference is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs); sign in first to use protected endpoints. Keep the terminal running while you use the app; press `Ctrl+C` to stop it.

## Using the browser

1. Expand a document in the left panel to browse its sections or rules. Use **Find a section** to filter the tree.
2. Select a passage to view its exact extracted text and citation, or use the research box to search across the indexed sources.
3. Create a research thread. The current search question can be used as the thread question.
4. Pin useful results to the selected thread. Add or edit the thread question and working notes, then save.
5. Choose **Print note** to open a clean print view. Use the browser’s print dialog to print or save as PDF.
6. Choose **Evaluation** in the top bar to see exact citation accuracy and refusal outcomes for the checked question set.

Threads are stored in the local SQLite database. They are for this local project instance and do not sync between users or machines.

## API examples

The interactive Swagger UI at `/docs` can call all documented endpoints after you sign in through the browser. For PowerShell, first create a cookie session:

```powershell
$password = Read-Host "Local LexiSource password"
$loginBody = @{
  username = "admin"
  password = $password
} | ConvertTo-Json
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/login `
  -ContentType "application/json" `
  -Body $loginBody `
  -WebSession $session
```

Keep the returned `$session` variable for the following calls.

### Search for passages

```powershell
$body = @{
  query = "What should a Data Fiduciary tell affected people and the Board after a personal data breach?"
  top_k = 3
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/search `
  -ContentType "application/json" `
  -Body $body `
  -WebSession $session | ConvertTo-Json -Depth 8
```

### Ask for grounded source wording

```powershell
$body = @{
  query = "What should a Data Fiduciary tell affected people and the Board after a personal data breach?"
  top_k = 3
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/ask `
  -ContentType "application/json" `
  -Body $body `
  -WebSession $session | ConvertTo-Json -Depth 8
```

`/ask` returns `supported`, an `answer`, and verified citations. If the query is below the configured support threshold, it returns a refusal and `closest_sections`. The threshold is based on the current evaluation set and is not a probability or a production-validated confidence score.

### Main routes

| Method and path | Purpose |
|---|---|
| `GET /` | Open the library browser |
| `GET /health` | Check that the service and SQLite connection are available |
| `POST /api/login`, `POST /api/logout` | Start or end the local signed-cookie session |
| `GET /documents` | List indexed source metadata |
| `GET /api/library/tree` | Get the source and section tree |
| `GET /api/library/chunks/{chunk_id}` | Get one passage with its verified citation |
| `POST /search` | Return ranked source passages and retrieval diagnostics |
| `POST /ask` | Return relevant source wording or refuse with closest sections |
| `GET /evaluation` | Open the evaluation dashboard |
| `GET /api/evaluation/report` | Read the generated evaluation metrics and question-level results |
| `GET`, `POST /api/threads` | List or create research threads |
| `GET`, `PATCH`, `DELETE /api/threads/{thread_id}` | Read, update, or delete a thread |
| `POST /api/threads/{thread_id}/pins` | Pin a verified passage to a thread |
| `PATCH`, `DELETE /api/threads/{thread_id}/pins/{chunk_id}` | Update or remove a pinned passage |
| `GET /threads/{thread_id}/print` | Open the printable research note |

All research, thread, and evaluation API routes require the login cookie. `/health`, `/login`, the login endpoint, static browser assets, and the API schema are available without a session. The local session expires after eight hours.

Search citations use the original filename, one-based physical PDF page numbers, and a verified section or rule label when available. Printed page labels are not used as a substitute for physical PDF pages.

## Evaluation and checks

The checked 40-question set is in [`docs/day1-evaluation.json`](docs/day1-evaluation.json): 32 answerable questions have an expected source, provision, and PDF page list; 8 unsupported questions have no expected citation. Run:

```powershell
uv run python scripts\validate_gold_set.py
uv run python scripts\validate_index.py
uv run python scripts\evaluate_retrieval.py
uv run python scripts\check_api.py
uv run pytest -q
uv run ruff check app scripts tests
```

The latest recorded evaluation is in [`docs/day2-evaluation-report.md`](docs/day2-evaluation-report.md). On the current 40-question set, exact citation accuracy is 56.3% at rank one and 93.8% in the top three. The refusal threshold is calibrated on this same set, not held-out data: 87.5% of unsupported questions were refused and 15.6% of answerable questions were incorrectly refused. These are in-sample diagnostics, not guarantees or calibrated probabilities. Run `uv run python scripts\evaluate_retrieval.py` to refresh the report and dashboard.

The test suite covers legal-aware parsing, citation validation, grounded refusal behavior, login sessions, and request input limits. Run it with `uv run pytest -q`.


See [`CHANGELOG.md`](CHANGELOG.md) for versioned changes.

## Project layout

```text
app/
  main.py             FastAPI routes, app startup, and request schemas
  auth.py             Local login and signed session-cookie middleware
  evaluation.py       Evaluation dashboard and report endpoint
  library.py          Library tree, research threads, pins, and print view
  retrieval.py        BM25 + semantic retrieval and rank fusion
  grounding.py        Extractive answers and refusal behavior
  citations.py        Citation validation against the SQLite corpus
  ingestion.py        PDF page extraction and index persistence
  chunking.py         Section/rule-aware chunking with page lineage
  models.py           SQLAlchemy tables
  templates/          Login, library, evaluation, and printable-note pages
  static/             Browser styles and interactions
corpus/               Supplied PDFs and supporting structured sources
docs/                 Requirements, source audit, architecture, reports, and gold set
scripts/              Ingestion, validation, evaluation, and API-check commands
tests/                Parser, citation, grounding, login, and validation tests
storage/              Created local SQLite index (ignored by Git)
dist/                 Versioned release staging directory (ignored by Git)
```


## Troubleshooting

### The app stops at startup with “Local login is missing or too weak”

From the project folder, configure the local credentials and start the app again:

```powershell
uv run python scripts\setup_local_auth.py
uv run uvicorn app.main:app --reload
```

Check that `.env` contains a username, a password of at least 12 characters, and a session secret of at least 32 characters. Do not paste the password or session secret into a bug report.

### PowerShell cannot find `uv`

Install [`uv`](https://docs.astral.sh/uv/) and open a new PowerShell window. The installer does not install `uv` itself. Confirm it is available with `uv --version`, then rerun `.install.ps1`.

### PowerShell blocks `install.ps1`

Run the installer with a process-scoped execution-policy override:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

### Login succeeds but protected pages or API requests return 401

Sign in again at `/login`. The local cookie expires after eight hours. Swagger UI requests must be made in the same browser session that has the login cookie. For PowerShell API calls, keep using the same `$session` variable returned by the login example.

### The installer reports that an existing index is invalid

The installer stops instead of replacing an existing database. Back up `storage\legal_research.sqlite3` first. Then rebuild and validate explicitly:

```powershell
uv run python scripts\ingest.py
uv run python scripts\validate_index.py
uv run python scripts\evaluate_retrieval.py
```

Re-ingestion can change chunk IDs and remove pins to old chunks. Keep a backup of the SQLite database if you need to preserve research threads.

### The embedding model is missing or cannot download

The first ingestion needs access to download `sentence-transformers/all-MiniLM-L6-v2`. Connect to the internet and run `uv run python scripts\ingest.py` again. Search and `/ask` use the cached model and report an error if its weights are unavailable.

### Port 8000 is already in use

Start Uvicorn on another port and use that port in the browser:

```powershell
uv run uvicorn app.main:app --reload --port 8001
```

Then open `http://127.0.0.1:8001/`.

### The evaluation screen has no report

Make sure the corpus has been ingested, then regenerate the evaluation file:

```powershell
uv run python scripts\evaluate_retrieval.py
```

Refresh `/evaluation` after the command finishes.

### A test or lint check fails

Run the failing command by itself to see its full output:

```powershell
uv run pytest -q
uv run ruff check app scripts tests
```

## Build a versioned release bundle

Build the source staging folder and SHA-256 manifest with:

```powershell
uv run python scripts\build_release.py
```

The default output is `dist\LexiSource-0.3.0-rc1`. It includes the source, tests, documentation, and supplied corpus, but excludes `.env`, `.venv`, and the local SQLite database.

To perform a clean install check, extract or copy the staged folder to a clean Windows directory, open PowerShell there, and follow **Requirements**, **Install and build the local index**, **Configure login**, and **Start the app** above. Confirm that the installer completes, the sign-in page opens, `/health` reports healthy, the library loads, and `/evaluation` shows metrics. The installer creates a fresh `.env` and SQLite index because neither is included in the source bundle.

## Demo video and release download

The versioned release ZIP and demo video are available in the [LexiSource Google Drive folder](https://drive.google.com/drive/folders/1eXESESmzso_YuaDzFLqAVhTyxfq_il-J).

## Uninstall local generated data

Stop Uvicorn with `Ctrl+C`. If you want to keep local research threads, back up the SQLite file before removing generated files:

```powershell
Copy-Item -LiteralPath .\storage\legal_research.sqlite3 -Destination .\LexiSource-research-backup.sqlite3
```

Then remove the virtual environment and local database:

```powershell
Remove-Item -Recurse -Force .\.venv
Remove-Item -Force .\storage\legal_research.sqlite3
```

Edit `.env` and remove only the `LEXISOURCE_` entries; it may contain unrelated settings. To uninstall the source itself, remove the project folder after preserving any backup you need. The downloaded embedding model may remain in the user-level Hugging Face cache and is shared with other local projects; leave it there unless you specifically intend to remove shared cached models.

## Scope and limitations

- Search quality is measured on a small 40-question set. The evaluation results are useful diagnostics, not a guarantee that a result is legally relevant or complete.
- The support threshold was calibrated on that same set. It needs evaluation on new, held-out questions before it can be treated as dependable.
- `/ask` quotes source sentences; it does not synthesize a legal analysis, resolve conflicting law, or explain how a rule applies to a fact pattern.
- PDF extraction and section labels have been validated against the supplied files, but legal currency and amendment completeness require separate source review. The supplied IT Act PDF’s version currency is not established.
- The app has a local single-user login, but no multi-user accounts, roles, cloud sync, rate limiting, or production deployment configuration. Credentials are stored in the Git-ignored `.env` file; do not expose this local prototype directly to the public internet.
- `0.3.0-rc1` is a release candidate.
- No OCR pass is included. The current supplied PDFs contain extractable text; a scanned or image-only PDF would need additional processing and review.

## Thank You!!!
