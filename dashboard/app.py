"""Streamlit dashboard:  streamlit run dashboard/app.py"""
import os

import duckdb
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Data Contract Drift Detector", layout="wide")
st.title("Data Contract Drift Detector")
st.caption("Smoke detector for data pipelines: watches API schemas and flags silent changes.")

COLORS = {"breaking": "#d62728", "warning": "#ff7f0e", "info": "#1f77b4"}

db_path = st.sidebar.text_input("DuckDB file", os.environ.get("DRIFT_DB", "data/demo.duckdb"))
if not os.path.exists(db_path):
    st.error(f"No database at `{db_path}`. Run `python run.py demo` first.")
    st.stop()


@st.cache_data(ttl=5)
def q(db, sql, params=None):
    con = duckdb.connect(db, read_only=True)
    try:
        return con.execute(sql, params or []).df()
    finally:
        con.close()


apis = q(db_path, "SELECT DISTINCT api_name FROM raw_snapshots ORDER BY 1")["api_name"].tolist()
if not apis:
    st.warning("Database is empty.")
    st.stop()
api = st.sidebar.selectbox("API", apis)

snaps = q(db_path, "SELECT snapshot_id, fetched_at FROM raw_snapshots WHERE api_name = ? ORDER BY 1", [api])
events = q(db_path, """
    SELECT e.event_id, s.fetched_at, e.field_path, e.drift_type, e.severity,
           e.detail, e.old_value, e.new_value, e.snapshot_id
    FROM drift_events e JOIN raw_snapshots s USING (snapshot_id)
    WHERE e.api_name = ? ORDER BY s.fetched_at DESC, e.event_id""", [api])

# ---- health score of the latest snapshot
latest = int(snaps["snapshot_id"].max())
latest_ev = events[events["snapshot_id"] == latest]
n_break = int((latest_ev["severity"] == "breaking").sum())
n_warn = int((latest_ev["severity"] == "warning").sum())
health = max(0, 100 - 25 * n_break - 8 * n_warn)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Snapshots", len(snaps))
c2.metric("Total drift events", len(events))
c3.metric("Breaking (latest)", n_break)
c4.metric("Warnings (latest)", n_warn)
c5.metric("Health score", f"{health}/100")

# ---- timeline
st.subheader("Drift timeline")
if events.empty:
    st.success("No drift detected yet.")
else:
    tl = (events.assign(day=events["fetched_at"].dt.strftime("%Y-%m-%d"))
                .groupby(["day", "severity"]).size().reset_index(name="events"))
    fig = px.bar(tl, x="day", y="events", color="severity", color_discrete_map=COLORS)
    st.plotly_chart(fig, width="stretch")

    st.subheader("Drift events")
    sev = st.multiselect("Severity", ["breaking", "warning", "info"], default=["breaking", "warning", "info"])
    st.dataframe(events[events["severity"].isin(sev)].drop(columns=["snapshot_id", "event_id"]),
                 width="stretch", hide_index=True)

# ---- field history
st.subheader("Field history")
fields = q(db_path, """SELECT DISTINCT f.field_path FROM field_stats f JOIN raw_snapshots s USING (snapshot_id)
                       WHERE s.api_name = ? ORDER BY 1""", [api])["field_path"].tolist()
field = st.selectbox("Field", fields)
hist = q(db_path, """SELECT s.fetched_at, f.data_type, f.null_rate, f.avg_val
                     FROM field_stats f JOIN raw_snapshots s USING (snapshot_id)
                     WHERE s.api_name = ? AND f.field_path = ? ORDER BY s.fetched_at""", [api, field])
left, right = st.columns(2)
if hist["avg_val"].notna().any():
    left.plotly_chart(px.line(hist, x="fetched_at", y="avg_val", markers=True, title="Average value"),
                      width="stretch")
else:
    left.info(f"Not numeric (type: {hist['data_type'].iloc[-1]})")
right.plotly_chart(px.line(hist, x="fetched_at", y="null_rate", markers=True, title="Null rate"),
                   width="stretch")

# ---- PII
st.subheader("PII findings")
pii = q(db_path, """SELECT s.fetched_at, f.field_path, f.pii_type, f.pii_match_rate
                    FROM field_stats f JOIN raw_snapshots s USING (snapshot_id)
                    WHERE s.api_name = ? AND f.pii_type IS NOT NULL ORDER BY s.fetched_at DESC""", [api])
if pii.empty:
    st.success("No PII detected in any snapshot.")
else:
    st.dataframe(pii, width="stretch", hide_index=True)
    st.caption("Only the PII type and match rate are stored. Raw values are redacted.")
