"""The drift engine. All comparison logic is plain SQL in DuckDB.

Two snapshots (previous, current) of the same API are FULL OUTER JOINed on
field_path. Each rule is then a SELECT over that joined table, and the rules
are UNION ALLed into one list of drift events.
"""
from datetime import datetime

NULL_JUMP = 0.10     # null rate rising by 10+ percentage points  -> warning
SCALE_RATIO = 50     # average changing 50x up or down             -> breaking

DRIFT_SQL = """
WITH j AS (
    SELECT
        COALESCE(c.field_path, p.field_path) AS field_path,
        p.field_path IS NOT NULL AS in_prev,
        c.field_path IS NOT NULL AS in_curr,
        p.data_type AS old_type,  c.data_type AS new_type,
        p.null_rate AS old_null,  c.null_rate AS new_null,
        p.avg_val   AS old_avg,   c.avg_val   AS new_avg,
        p.pii_type  AS old_pii,   c.pii_type  AS new_pii,
        c.pii_match_rate AS new_pii_rate
    FROM (SELECT * FROM field_stats WHERE snapshot_id = $prev) p
    FULL OUTER JOIN
         (SELECT * FROM field_stats WHERE snapshot_id = $curr) c
      ON p.field_path = c.field_path
)
-- 1. structural: field removed
SELECT field_path, 'structural' AS drift_type, 'breaking' AS severity,
       'field removed' AS detail,
       CAST(old_type AS VARCHAR) AS old_value, CAST(NULL AS VARCHAR) AS new_value
FROM j WHERE in_prev AND NOT in_curr

UNION ALL -- 2. structural: field added
SELECT field_path, 'structural', 'info', 'field added',
       CAST(NULL AS VARCHAR), CAST(new_type AS VARCHAR)
FROM j WHERE in_curr AND NOT in_prev

UNION ALL -- 3. structural: data type changed
SELECT field_path, 'structural', 'breaking',
       'type changed: ' || old_type || ' -> ' || new_type,
       CAST(old_type AS VARCHAR), CAST(new_type AS VARCHAR)
FROM j WHERE in_prev AND in_curr
         AND old_type <> new_type AND old_type <> 'null' AND new_type <> 'null'

UNION ALL -- 4. statistical: null rate jumped
SELECT field_path, 'statistical', 'warning',
       'null rate rose by ' || CAST(ROUND((new_null - old_null) * 100) AS INTEGER) || ' points',
       CAST(ROUND(old_null, 3) AS VARCHAR), CAST(ROUND(new_null, 3) AS VARCHAR)
FROM j WHERE in_prev AND in_curr AND new_null - old_null >= $null_jump

UNION ALL -- 5. semantic: values changed by an order of magnitude (unit change)
SELECT field_path, 'semantic', 'breaking',
       'average changed ' ||
         CAST(ROUND(CASE WHEN ABS(new_avg) >= ABS(old_avg)
                         THEN new_avg / old_avg ELSE old_avg / new_avg END, 1) AS VARCHAR)
         || 'x (possible unit/scale change)',
       CAST(ROUND(old_avg, 3) AS VARCHAR), CAST(ROUND(new_avg, 3) AS VARCHAR)
FROM j WHERE in_prev AND in_curr
         AND old_avg IS NOT NULL AND new_avg IS NOT NULL
         AND old_avg <> 0 AND new_avg <> 0
         AND (ABS(new_avg / old_avg) >= $scale OR ABS(old_avg / new_avg) >= $scale)

UNION ALL -- 6. PII: sensitive data newly appeared in a field
SELECT field_path, 'pii', 'breaking',
       'PII detected: ' || new_pii || ' in ' ||
         CAST(CAST(ROUND(new_pii_rate * 100) AS INTEGER) AS VARCHAR) || '% of sampled values',
       CAST(old_pii AS VARCHAR), CAST(new_pii AS VARCHAR)
FROM j WHERE in_curr AND new_pii IS NOT NULL AND (old_pii IS NULL OR old_pii <> new_pii)
"""

_SEVERITY_ORDER = {"breaking": 0, "warning": 1, "info": 2}


def detect(con, prev_id, curr_id):
    """Compare two snapshots and return a list of drift-event dicts."""
    cur = con.execute(DRIFT_SQL, {
        "prev": prev_id, "curr": curr_id,
        "null_jump": NULL_JUMP, "scale": SCALE_RATIO,
    })
    cols = [d[0] for d in cur.description]
    events = [dict(zip(cols, row)) for row in cur.fetchall()]
    events.sort(key=lambda e: (_SEVERITY_ORDER[e["severity"]], e["field_path"]))
    return events


def save_events(con, api_name, snap_id, prev_id, events):
    next_id = con.execute("SELECT COALESCE(MAX(event_id), 0) + 1 FROM drift_events").fetchone()[0]
    now = datetime.now()
    for i, e in enumerate(events):
        con.execute(
            "INSERT INTO drift_events VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [next_id + i, snap_id, prev_id, api_name, e["field_path"], e["drift_type"],
             e["severity"], e["detail"], e["old_value"], e["new_value"], now],
        )
