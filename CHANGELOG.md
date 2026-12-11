# Changelog

Notable changes to LexiSource are recorded here.

## 0.3.0-rc1 — 2026-12-11

### Added

- A Windows PowerShell installer that uses `uv`, prepares local login credentials, indexes the bundled corpus on first install, generates evaluation data, and runs validation and tests.
- Local single-user sign-in with an expiring, signed HTTP-only session cookie and validated request inputs.
- An evaluation dashboard with exact citation accuracy, top-three citation accuracy, unsupported-question refusal rate, and supported-question false-refusal rate.
- Unit tests for section-aware parsing, citation validation, answer refusal, login, and input validation.
- A versioned source-release staging command that generates SHA-256 checksums and excludes `.env`, the local database, and virtual environments.
- README guidance for installation, configuration, use, troubleshooting, tests, and uninstalling local generated data.

### Measured behavior

- On the current 40-question evaluation set, exact citation accuracy is 56.3% at rank one and 93.8% within the top three.
- At the threshold calibrated on that same set, 87.5% of unsupported questions were refused and 15.6% of answerable questions were refused.

These figures are in-sample diagnostics. The threshold has not been checked on an independent set. The planned hand review of twenty answers against bare Act text remains to be completed before treating this candidate as a final release.
