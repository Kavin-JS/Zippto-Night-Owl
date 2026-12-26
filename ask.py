"""Ask the data: turns a plain question into SQL by keyword and runs it. No LLM, so it cannot invent a number."""
import re
import duckdb

METRICS = [  # first match wins, so specific phrases come before general ones
    (r"repeat", "repeat_pct", None),
    (r"refund", "refund_pct", "100 * sum(refund) / sum(gmv)"),
    (r"on.?time|late deliver|punctual", "on_time_pct", "100 * avg(on_time::INT)"),
    (r"margin|profit|loss|lose|losing|money", "margin_per_order", "avg(margin)"),
    (r"\baov\b|average order|order value|basket", "aov", "avg(gmv)"),
    (r"net gmv", "net_gmv", "sum(gmv - refund)"),
    (r"\bgmv\b|sales|revenue", "gmv", "sum(gmv)"),
    (r"customers|users|people", "customers", "count(DISTINCT customer_id)"),
    (r"orders|how many|volume|demand", "orders", "count(*)"),
]
CITIES = {"Bengaluru": r"bengaluru|bangalore|\bblr\b", "Mumbai": r"mumbai|bombay",
          "Gurugram": r"gurugram|gurgaon", "Hyderabad": r"hyderabad|\bhyd\b"}
GROUPS = [("city", r"by city|by cities|which city|each city|per city|cities"), ("store_id", r"by store|which store|each store|per store"),
          ("hour", r"by hour|which hour|each hour|per hour|hourly"), ("week", r"by week|which week|each week|per week|weekly|trend"),
          ("grp", r"by group|free delivery (and|vs|versus|or|against)|experiment groups?|waiver")]

def to_sql(question):
    """Return (sql, name of the metric), or None when no known metric is mentioned."""
    q = question.lower()
    hit = next(((name, expr) for pat, name, expr in METRICS if re.search(pat, q)), None)
    if hit is None or re.search(r"\bwhy\b|should we|next (week|month|year)|forecast|predict", q):
        return None
    name, expr = hit
    where = []
    cities = [c for c, pat in CITIES.items() if re.search(pat, q)]
    by = [g for g, pat in GROUPS if re.search(pat, q)]
    if cities:
        where.append("city IN (" + ", ".join(f"'{c}'" for c in cities) + ")")
        if len(cities) > 1 and "city" not in by:
            by.append("city")
    night, day = re.search(r"night|midnight", q), re.search(r"\bday\b|daytime", q)
    if night and day:
        by.append("band")
    elif night or day:
        where.append(f"band = '{'night' if night else 'day'}'")
    if "grp" not in by and re.search(r"control|free", q):
        where.append(f"grp = '{'control' if 'control' in q else 'free_delivery'}'")
    weeks = re.search(r"weeks? (\d+)(?:\s*(?:-|–|to|and)\s*(\d+))?", q)
    if weeks:
        a, b = int(weeks[1]), int(weeks[2] or weeks[1])
        where.append(f"week BETWEEN {min(a, b)} AND {max(a, b)}")
    elif re.search(r"before launch|pre.?launch", q):
        where.append("week < 9")
    elif not re.search(r"all (16 )?weeks|all time|overall", q):
        where.append("week >= 9")
    cols = ", ".join(by)
    cond = "\nWHERE " + " AND ".join(where) if where else ""
    if name == "repeat_pct":
        inner = f"SELECT {cols + ', ' if by else ''}count(*) AS n FROM orders{cond}\n  GROUP BY {cols + ', ' if by else ''}customer_id"
        sql = f"SELECT {cols + ', ' if by else ''}100 * avg((n >= 2)::INT) AS repeat_pct\nFROM ({inner})"
    else:
        sql = f"SELECT {cols + ', ' if by else ''}{expr} AS {name}\nFROM orders{cond}"
    if by:
        order = cols if by[0] in ("week", "hour") else name + (" ASC" if re.search(r"worst|lowest|least|lose|losing|loss", q) else " DESC")
        sql += f"\nGROUP BY {cols}\nORDER BY {order}"
    return sql, name

def ask(question, orders):
    parsed = to_sql(question)
    if parsed is None:
        return None
    con = duckdb.connect()
    con.register("orders", orders)
    return parsed[0], parsed[1], con.execute(parsed[0]).df()

if __name__ == "__main__":
    from night import load
    o = load()[0]
    get = lambda q: ask(q, o)[2]
    assert round(get("margin per night order").iloc[0, 0], 2) == -21.52
    assert get("which city loses the most money at night?").city[0] == "Hyderabad"
    assert round(get("night repeat rate").iloc[0, 0], 2) == 85.72
    assert get("how many orders overall").iloc[0, 0] == 316981
    assert set(get("AOV night vs day").band) == {"night", "day"}
    assert len(get("on-time by hour in Bangalore, weeks 10 to 12")) > 4
    assert round(get("refund rate for day orders").iloc[0, 0], 2) == 1.81
    assert ask("why is the sky blue", o) is None
    print("ok")
