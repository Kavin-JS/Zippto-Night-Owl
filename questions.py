"""The 12 business questions: the query for each answer and how to print its result.
Run on the tables analysis.sql builds. prepare_data.py saves the answers to facts.json."""
inr = lambda x: f"{'−' if x < 0 else ''}₹{abs(x):,.2f}"
def rupees(x):
    """Whole rupees with Indian digit grouping, e.g. ₹3,21,23,772."""
    s = f"{x:.0f}"
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return "₹" + (head + "," + tail if head else tail)
bands = lambda f: lambda r: " · ".join(f"{b.capitalize()} {f(v)}" for b, v in sorted(r, reverse=True))
pct = lambda x: f"{x:.2f}%"
one = lambda f: lambda r: f(r[0][0])

QUESTIONS = [
    ("Delivered orders after cleaning, all 16 weeks",
     "SELECT count(*) FROM orders", one("{:,}".format)),
    ("Net GMV by city since launch, ranked",
     "SELECT city, sum(gmv - refund) AS net_gmv\nFROM econ GROUP BY city ORDER BY net_gmv DESC",
     lambda r: " · ".join(f"{c} {rupees(v)}" for c, v in r)),
    ("Night share of orders since launch",
     "SELECT 100 * avg((band = 'night')::INT) FROM econ", one(pct)),
    ("Average order value, night and day",
     "SELECT band, avg(gmv) FROM econ GROUP BY band", bands(inr)),
    ("On-time %, night and day",
     "SELECT band, 100 * avg((delivered_minutes <= promised_minutes)::INT)\nFROM econ GROUP BY band", bands(pct)),
    ("Contribution margin per order, night and day",
     "SELECT band, sum(before_store - store_cost) / sum(orders)\nFROM margin_city GROUP BY band", bands(inr)),
    ("City with the most negative margin per night order",
     "SELECT city, (before_store - store_cost) / orders AS cm\nFROM margin_city WHERE band = 'night' ORDER BY cm LIMIT 1",
     lambda r: f"{r[0][0]} {inr(r[0][1])}"),
    ("Night repeat rate (2 or more night orders)",
     "SELECT 100 * avg((n >= 2)::INT)\nFROM (SELECT count(*) AS n FROM econ WHERE band = 'night' GROUP BY customer_id)", one(pct)),
    ("Refund rate, % of GMV, night and day",
     "SELECT band, 100 * sum(refund) / sum(gmv) FROM econ GROUP BY band", bands(pct)),
    ("Duplicate order rows removed",
     "SELECT (SELECT count(*) FROM norm) - (SELECT count(*) FROM dedup)", one("{:,}".format)),
    ("Raw rows with timestamps in UTC",
     "SELECT count(*) FROM raw WHERE created_at LIKE '%Z'", one("{:,}".format)),
    ("Night orders per assigned user, free delivery and control",
     "SELECT experiment_group, count(e.order_id) / count(DISTINCT a.customer_id) AS per_user\n"
     "FROM read_csv('experiment_assignment.csv') a\n"
     "LEFT JOIN econ e ON e.customer_id = a.customer_id AND e.band = 'night'\n"
     "GROUP BY experiment_group ORDER BY experiment_group",
     lambda r: f"Free {r[1][1]:.3f} · Control {r[0][1]:.3f} · Lift +{100*(r[1][1]/r[0][1]-1):.2f}%"),
]

QUALITY = {
    "raw": "SELECT count(*) FROM raw",
    "utc": "SELECT count(*) FROM raw WHERE created_at LIKE '%Z'",
    "city": "SELECT count(*) FROM raw WHERE city NOT IN ('Mumbai', 'Bengaluru', 'Gurugram', 'Hyderabad')",
    "duplicates": "SELECT (SELECT count(*) FROM norm) - (SELECT count(*) FROM dedup)",
    "tests": "SELECT count(*) FROM raw WHERE is_test",
    "cancelled": "SELECT count(*) FROM raw WHERE status = 'CANCELLED'",
    "refunds": "SELECT count(*) FROM raw WHERE status = 'REFUNDED'",
    "clean": "SELECT count(*) FROM orders",
    "night_share": "SELECT 100 * avg((band = 'night')::INT) FROM orders WHERE since_launch",
}
