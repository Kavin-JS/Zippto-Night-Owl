"""Calculations behind the dashboard: data loading, experiment readout and the policy simulator."""
import numpy as np
import pandas as pd

STORE_COST = 2300   # per night-enabled store per night, cost_sheet.json
NIGHTS = 56         # 28 Sep to 22 Nov

def load():
    o = pd.read_parquet("orders.parquet")
    s = pd.read_parquet("stores.parquet")
    u = pd.read_parquet("users.parquet")
    # Night store cost: every night-enabled store, 7 nights a week from week 9,
    # spread evenly over that city-week's night orders
    cost = s[s.night_enabled].groupby("city").size() * 7 * STORE_COST
    night = (o.band == "night") & (o.week >= 9)
    n = o[night].groupby(["city", "week"])["order_id"].transform("size")
    o["store_cost"] = 0.0
    o.loc[night, "store_cost"] = o.loc[night, "city"].map(cost) / n
    o["margin"] = o.unit_margin - o.store_cost
    return o, s, u

def compare(free, control):
    """Difference in means with a 95% interval (Welch)."""
    diff = free.mean() - control.mean()
    half = 1.96 * np.sqrt(free.var() / len(free) + control.var() / len(control))
    return {"Control": control.mean(), "Free delivery": free.mean(), "Difference": diff, "low": diff - half, "high": diff + half}

def readout(o, users, weeks):
    """Free delivery against control over every assigned user, including those who never ordered."""
    x = o[o.week.isin(weeks) & o.customer_id.isin(users.customer_id)]
    night, day = x[x.band == "night"], x[x.band == "day"]
    u = users.set_index("customer_id")
    per_user = lambda s: s.reindex(u.index, fill_value=0)
    orders = per_user(night.groupby("customer_id").size())
    after_refunds = lambda d: per_user((d.unit_margin - d.refund).groupby(d.customer_id).sum())
    before = o[(o.week < 9) & o.customer_id.isin(users.customer_id)]
    free = u.grp == "free_delivery"
    split = lambda s: compare(s[free], s[~free])
    return pd.DataFrame({
        "Pre-launch orders per user (balance check)": split(per_user(before.groupby("customer_id").size())),
        "Conversion: % who ordered at night": split(100.0 * (orders > 0)),
        "Frequency: night orders per user": split(orders),
        "Night AOV (₹)": compare(night.gmv[night.grp == "free_delivery"], night.gmv[night.grp == "control"]),
        "Night margin per user (₹)": split(after_refunds(night)),
        "Margin per user, all orders (₹)": split(after_refunds(x)),
        "Day orders per user": split(per_user(day.groupby("customer_id").size())),
    }).T

def weekly_lift(o, users, weeks):
    """Lift in night orders per user for each week, as % of control, with a 95% interval."""
    u = users.set_index("customer_id")
    free = u.grp == "free_delivery"
    night = o[(o.band == "night") & o.customer_id.isin(u.index)]
    rows = []
    for w in weeks:
        n = night[night.week == w].groupby("customer_id").size().reindex(u.index, fill_value=0)
        c = compare(n[free], n[~free])
        # shortcut: treats the control mean as fixed, so intervals are slightly narrow
        rows.append({"week": w - 8, **{k: 100 * c[v] / c["Control"] for k, v in
                     {"lift": "Difference", "low": "low", "high": "high"}.items()}})
    return pd.DataFrame(rows)

def simulate(o, users, stores, waiver="half", open_stores=None, kept=0.0, store_cost=STORE_COST, refunds=False):
    """Night profit by city over the 8 weeks since launch under a different policy.

    waiver: "half" uses what happened; "none" / "all" scale up the control / free group's behaviour.
    open_stores: night stores open per city. kept: share of a closed store's orders other stores pick up.
    """
    x = o[(o.band == "night") & (o.week >= 9)]
    value = x.unit_margin - (x.refund if refunds else 0)
    totals = value.groupby([x.city, x.grp]).agg(["sum", "size"])
    have = stores[stores.night_enabled].groupby("city").size()
    people = users.groupby(["city", "grp"]).size()
    rows = {}
    for city, n in have.items():
        k = n if open_stores is None else open_stores[city]
        if waiver == "half":
            margin, orders = totals.loc[city].sum()
        else:
            g = "control" if waiver == "none" else "free_delivery"
            margin, orders = totals.loc[(city, g)] * people[city].sum() / people[city, g]
        served = k / n + (1 - k / n) * kept if k else 0.0
        rows[city] = {"stores": k, "orders": orders * served, "before_store": margin * served,
                      "store_cost": k * store_cost * NIGHTS, "profit": margin * served - k * store_cost * NIGHTS}
    return pd.DataFrame(rows).T

def breakeven_kept(row, open_n, store_cost=STORE_COST):
    """Share of closed stores' orders a city must keep to break even with open_n stores."""
    own = open_n / row.stores
    return (open_n * store_cost * NIGHTS / row.before_store - own) / (1 - own)

if __name__ == "__main__":
    o, s, u = load()
    today = simulate(o, u, s)
    night = o[(o.band == "night") & (o.week >= 9)]
    assert abs(today.profit.sum() - night.margin.sum()) < 1          # simulator agrees with the dashboard margin
    assert round(today.profit.sum() / today.orders.sum(), 2) == -21.52  # and with answer 6
    none = simulate(o, u, s, "none")
    shut = simulate(o, u, s, open_stores={c: 0 for c in today.index}, kept=1)
    assert (shut.profit == 0).all()
    k = breakeven_kept(none.loc["Hyderabad"], 2)
    half = simulate(o, u, s, "none", {**dict(none.stores), "Hyderabad": 2}, kept=k)
    assert abs(half.profit["Hyderabad"]) < 1
    print(today.round(0), none.round(0), sep="\n")
    print("after refunds: today", round(simulate(o, u, s, refunds=True).profit.sum()),
          "| no waiver", simulate(o, u, s, "none", refunds=True).profit.round().to_dict())
    print("orders to keep, 2 stores / 1 store:",
          {c: (round(breakeven_kept(none.loc[c], 2), 2), round(breakeven_kept(none.loc[c], 1), 2)) for c in ("Hyderabad", "Gurugram")})
    print("ok")
