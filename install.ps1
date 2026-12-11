param(
    [switch]$SkipEvaluation
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$DatabasePath = Join-Path $ProjectRoot "storage\legal_research.sqlite3"
Push-Location $ProjectRoot
try {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw "uv is required. Install it from https://docs.astral.sh/uv/, then run .\install.ps1 again."
    }

    Write-Host "Installing Python dependencies with uv..." -ForegroundColor Cyan
    uv sync
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed with exit code $LASTEXITCODE" }

    Write-Host "Configuring local login..." -ForegroundColor Cyan
    uv run python scripts\setup_local_auth.py
    if ($LASTEXITCODE -ne 0) { throw "Local login setup failed with exit code $LASTEXITCODE" }

    Write-Host "Auditing the supplied corpus..." -ForegroundColor Cyan
    uv run python scripts\audit_sources.py
    if ($LASTEXITCODE -ne 0) { throw "Source audit failed with exit code $LASTEXITCODE" }

    if (Test-Path -LiteralPath $DatabasePath) {
        Write-Host "Checking the existing local corpus index..." -ForegroundColor Cyan
    }
    else {
        Write-Host "Extracting and indexing the included PDFs..." -ForegroundColor Cyan
        uv run python scripts\ingest.py
        if ($LASTEXITCODE -ne 0) { throw "Corpus ingestion failed with exit code $LASTEXITCODE" }
    }

    Write-Host "Validating the index and gold set..." -ForegroundColor Cyan
    uv run python scripts\validate_index.py
    if ($LASTEXITCODE -ne 0) {
        throw "Index validation failed. If this is a new install, inspect the error; if sources changed, back up the database and rebuild with uv run python scripts\ingest.py."
    }
    uv run python scripts\validate_gold_set.py
    if ($LASTEXITCODE -ne 0) { throw "Gold-set validation failed with exit code $LASTEXITCODE" }

    if (-not $SkipEvaluation) {
        Write-Host "Generating evaluation data for the evaluation screen..." -ForegroundColor Cyan
        uv run python scripts\evaluate_retrieval.py
        if ($LASTEXITCODE -ne 0) { throw "Retrieval evaluation failed with exit code $LASTEXITCODE" }
    }

    Write-Host "Running the automated checks..." -ForegroundColor Cyan
    uv run pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Automated checks failed with exit code $LASTEXITCODE" }
    uv run ruff check app scripts tests
    if ($LASTEXITCODE -ne 0) { throw "Ruff checks failed with exit code $LASTEXITCODE" }

    Write-Host "LexiSource setup completed. Start the app with: uv run uvicorn app.main:app --reload" -ForegroundColor Green
    Write-Host "Then open http://127.0.0.1:8000/ and sign in with the configured local credentials."
    if ($SkipEvaluation) { Write-Host "Evaluation was skipped; use uv run python scripts\evaluate_retrieval.py before opening /evaluation." }
}
finally {
    Pop-Location
}
