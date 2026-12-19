# Presentation Guide: Data Contract Drift Detector

## 1. The 30-second pitch (memorize this)
"Data pipelines trust outside data, like APIs. When a provider silently changes something, a field
name, a type, a unit, nothing crashes, but reports become wrong. I built a tool that polls APIs
daily, records the shape of the data, compares it to yesterday using SQL in DuckDB, and raises
alerts with severity: structural, statistical, semantic and PII drift. It has a dashboard,
14 automated tests, and runs daily on GitHub Actions."

## 2. The problem in one example
An API returns `amount: 250` (rupees). One day it returns `amount: 25000` (paise). No error.
Every report is 100x wrong. Silent failures are worse than crashes because nobody knows.

## 3. How data flows (explain with this diagram)
```
API -> poller.py -> pipeline.ingest():
   1. profiler.py   flatten JSON, compute stats per field, scan for PII
   2. redact        replace PII values before saving
   3. store         raw_snapshots + field_stats (DuckDB)
   4. drift.py      SQL compares previous snapshot vs this one
   5. save          drift_events table
-> dashboard/app.py (Streamlit) reads the tables
```

## 4. The three tables
- raw_snapshots: one row per API call (payload with PII redacted)
- field_stats: one row per field per call: type, null_rate, min/max/avg, distinct count, pii_type
- drift_events: one row per detected change: field, drift type, severity, old and new value

## 5. Each module, what to say

**profiler.py: flatten + profile.** Nested JSON becomes paths like `orders[].amount` (`[]` means
"inside a list"). For each path I compute the dominant type, null rate, min/max/avg for numbers,
and distinct count. This "shape" is what we compare over time.

**pii.py: three layers.** (1) column-name hints like email/phone, low confidence. (2) regex for
email, Indian phone, Aadhaar, PAN, credit card. (3) checksum validation: Verhoeff for Aadhaar,
Luhn for cards, so a random 12-digit number is not called an Aadhaar. A field is flagged only if
30%+ of sampled values match. Only the type and match rate are stored.

**drift.py: the SQL engine.** I FULL OUTER JOIN the previous and current field_stats on field_path.
Then each rule is a SELECT, and they are UNION ALLed:
1. removed: in previous, not in current: breaking
2. added: in current, not in previous: info
3. type changed: breaking
4. null rate up 10+ points: warning
5. average changed 50x either way: breaking (likely unit change)
6. PII newly appeared: breaking
Why FULL OUTER JOIN: it keeps fields that exist on only one side, which is how removed/added
fields show up.

**pipeline.py:** one `ingest()` function tying it together. Tests and the CLI use the same code.

**poller.py:** requests with retries and backoff; if one API fails, the others still run.

**mock_api.py:** a fake orders API with a "drifted" mode that breaks six things at once. It exists
so the demo and tests do not depend on a real API misbehaving.

**dashboard/app.py:** KPIs, health score (100 - 25 per breaking - 8 per warning in the latest
snapshot), drift timeline, filterable events table, field history charts, PII findings.

## 6. Live demo script (3 minutes)
```bash
python run.py demo --baseline-only    # 3 healthy days, "no drift detected" x3
streamlit run dashboard/app.py        # show health 100/100, no events
python run.py mock drifted            # the API "changes overnight"
# refresh browser: health drops, 7 events appear
```
Expected output for the drifted day:
```
[BREAKING] semantic    orders[].amount        average changed ~100x (possible unit/scale change)
[BREAKING] pii         orders[].notes         PII detected: phone_in in ~47% of sampled values
[BREAKING] structural  orders[].order_id      type changed: integer -> string
[BREAKING] structural  orders[].status        field removed
[WARNING]  statistical orders[].discount      null rate rose by ~47 points
[info]     structural  orders[].channel       field added
[info]     structural  orders[].order_status  field added   (status was renamed)
```
Point out: 3 healthy days produced zero alerts, so it does not cry wolf.

## 7. Likely questions and answers
**Why DuckDB?** Embedded, zero setup, fast columnar analytics, full SQL; the same SQL would move to
Snowflake or BigQuery.
**How do you avoid false alarms?** Thresholds (10 points, 50x), severity levels, a 30% PII match
threshold, checksum validation, and a test proving stable data gives no breaking/warning events.
**How do you detect a rename?** Currently as removed + added. Extension: match removed and added
fields with the same type and similar value stats.
**Do you store personal data?** No. Raw payloads are redacted for PII fields before saving;
field_stats holds only the type and match rate.
**How would it scale?** Airflow/Dagster for scheduling, a warehouse instead of a file, Kafka for
streaming, per-field rolling baselines, Slack/email alerts, data contracts defined in YAML.
**What are the limitations?** The semantic rule uses averages only (near-zero fields can
false-alarm); PII under the 30% threshold is not redacted; regex cannot find names or addresses
(Presidio could); a committed .duckdb file is not production storage.
**How did you test it?** 14 pytest tests: PII validators, flattening and stats, every drift type
via the mock API, no false alarms, and that raw phone numbers never reach storage.

## 8. Glossary
- Data contract: the agreed shape of data (fields, types, meaning)
- Schema drift: the shape changes
- Semantic drift: same shape, different meaning (units)
- Snapshot: one recorded API response and its stats
- PII: personally identifiable information
- Verhoeff / Luhn: checksum algorithms for Aadhaar / card numbers
- FULL OUTER JOIN: join that keeps unmatched rows from both sides
- CTE: the `WITH j AS (...)` block in drift.py

## 9. Before you present: checklist
1. `pip install -r requirements.txt`
2. `python -m pytest -q` shows 14 passed
3. `python run.py demo` runs; `streamlit run dashboard/app.py` opens
4. Run `python run.py poll` once. I could not test the real APIs from my sandbox (network
   blocked). If one URL fails it prints [fail] and the others continue. Check `src/sources.py`.
5. Push to GitHub and run the workflow once (Actions tab, "Run workflow") for the daily-job story.
6. Practice the demo twice and the 30-second pitch out loud.
