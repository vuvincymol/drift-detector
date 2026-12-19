# Data Contract Drift Detector

A smoke detector for data pipelines. It polls APIs on a schedule, records the "shape" of each
response (field names, types, null rates, value ranges, PII), compares it to the previous run
**in SQL (DuckDB)**, and raises drift events with a severity.

| Drift type  | Example                               | Severity        |
|-------------|---------------------------------------|-----------------|
| structural  | field removed / added / type changed  | breaking / info |
| statistical | null rate +10 points                  | warning         |
| semantic    | average changes 50x (rupees to paise) | breaking        |
| pii         | phone / email / Aadhaar appears       | breaking        |

## Quick start
```bash
pip install -r requirements.txt
python -m pytest -q              # 14 tests
python run.py demo               # 3 healthy days + 1 drifted day on a mock API
streamlit run dashboard/app.py   # open the dashboard
python run.py poll               # poll real public APIs (see src/sources.py)
```

## Live demo
```bash
python run.py demo --baseline-only   # healthy history
python run.py mock drifted           # "the API changed overnight" -> events appear
```

## Layout
```
run.py               CLI (poll, demo, mock)
src/db.py            DuckDB tables
src/poller.py        fetch APIs with retries
src/profiler.py      flatten JSON, compute field stats, redact PII
src/pii.py           regex + Luhn/Verhoeff checksum PII detection
src/drift.py         the SQL drift engine
src/pipeline.py      ingest(): profile -> redact -> store -> compare -> save events
src/mock_api.py      fake API that can be "broken" on purpose
dashboard/app.py     Streamlit dashboard
tests/               14 pytest tests
.github/workflows/   daily scheduled run
```
Full explanation: `docs/PRESENTATION_GUIDE.md`

## Limitations
- Semantic rule only compares averages (a field hovering near 0 can false-alarm).
- A field is redacted only when 30%+ of sampled values match a PII pattern.
- Rename detection = a removed field plus an added field.
- A committed DuckDB file is fine for a portfolio, not for production.
