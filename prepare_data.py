"""Build the small files the dashboard reads. Run: python prepare_data.py <dataset folder>"""
import json, os, re, sys, pathlib, duckdb
from questions import QUALITY, QUESTIONS
here = pathlib.Path(__file__).resolve().parent
sql = (here/'analysis.sql').read_text()
os.chdir(sys.argv[1])

def build(sql):
    c = duckdb.connect()
    for s in c.extract_statements(re.sub(r'(?m)^\.print.*$', '', sql)):
        c.execute(s)
    return c

c = build(sql)
c.execute(f"""COPY (SELECT order_id, customer_id, store_id, city, band, hour(ts)::TINYINT AS hour, ts::DATE AS date,
  (datediff('day', DATE '2026-08-03', ts::DATE)//7+1)::TINYINT AS week,
  experiment_group AS grp, gmv, refund, net_rev-rider-pack AS unit_margin,
  delivered_minutes<=promised_minutes AS on_time
 FROM (SELECT o.*, k.gross_margin_on_goods*(gmv-discount)+delivery_fee AS net_rev,
   h.rider_cost_per_order AS rider, k.packaging_cost_per_order AS pack
   FROM orders o CROSS JOIN costs k JOIN read_csv('cost_rider_by_hour.csv') h ON h.hour=hour(o.ts))
 JOIN read_csv('experiment_assignment.csv') USING (customer_id))
 TO '{here}/orders.parquet' (COMPRESSION zstd)""")
c.execute(f"""COPY (SELECT customer_id, city, experiment_group AS grp FROM read_csv('experiment_assignment.csv') a
 JOIN read_csv('customers.csv') b USING (customer_id)) TO '{here}/users.parquet'""")
c.execute(f"COPY (SELECT * FROM read_csv('stores.csv')) TO '{here}/stores.parquet'")

# Answers and data-quality counts shown on the dashboard, plus the night share if UTC stamps were left alone
facts = {"answers": [{"question": q, "sql": s, "answer": show(c.execute(s).fetchall())} for q, s, show in QUESTIONS],
         "quality": {k: c.execute(s).fetchone()[0] for k, s in QUALITY.items()}}
assert "INTERVAL '330 minutes'" in sql
no_utc_fix = build(sql.replace("INTERVAL '330 minutes'", "INTERVAL '0 minutes'"))
facts["quality"]["night_share_without_utc_fix"] = no_utc_fix.execute(QUALITY["night_share"]).fetchone()[0]
(here/'facts.json').write_text(json.dumps(facts, ensure_ascii=False, indent=1))
