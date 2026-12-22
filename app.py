import altair as alt
import pandas as pd
import streamlit as st

from forecast import backtest, daily, fit_predict

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
NIGHT_STORE_COST = 2300

@st.cache_data
def load():
    o = pd.read_parquet("orders.parquet")
    s = pd.read_parquet("stores.parquet")
    u = pd.read_parquet("users.parquet")
    # Night store cost: every night-enabled store, 7 nights a week from week 9,
    # spread evenly over that city-week's night orders
    cost = s[s.night_enabled].groupby("city").size() * 7 * NIGHT_STORE_COST
    night = (o.band == "night") & (o.week >= 9)
    n = o[night].groupby(["city", "week"])["order_id"].transform("size")
    o["store_cost"] = 0.0
    o.loc[night, "store_cost"] = o.loc[night, "city"].map(cost) / n
    o["margin"] = o.unit_margin - o.store_cost
    return o, s, u

o, stores, users = load()
st.title("🦉 Zippto Night Owl: do late-night orders make money?")

side = st.sidebar
cities = side.multiselect("City", sorted(o.city.unique()), sorted(o.city.unique()))
bands = side.multiselect("Hour band", ["day", "night"], ["day", "night"])
w1, w2 = side.slider("Week (9 = night launch, 28 Sep)", 1, 16, (9, 16))
groups = side.multiselect("Experiment group", ["control", "free_delivery"], ["control", "free_delivery"])
refunds = side.checkbox("Deduct refunds from margin", False)

d = o[o.city.isin(cities) & o.band.isin(bands) & o.week.between(w1, w2) & o.grp.isin(groups)].copy()
if refunds:
    d["margin"] -= d.refund
    d["unit_margin"] -= d.refund
if d.empty:
    st.warning("No orders match these filters.")
    st.stop()

def summary(x, by):
    g = x.groupby(by)
    return pd.DataFrame({
        "orders": g.size(), "GMV": g.gmv.sum(), "AOV": g.gmv.mean(),
        "margin_per_order": g.margin.mean(), "on_time_pct": 100 * g.on_time.mean(),
    }).round(2)

overview, economics, experiment, forecast = st.tabs(["Overview", "Night economics", "Experiment", "Forecast"])

with overview:
    per_customer = d.groupby("customer_id").size()
    k = st.columns(6)
    k[0].metric("Orders", f"{len(d):,}")
    k[1].metric("GMV", f"₹{d.gmv.sum()/1e7:.2f} cr")
    k[2].metric("AOV", f"₹{d.gmv.mean():.0f}")
    k[3].metric("Margin / order", f"₹{d.margin.mean():.2f}")
    k[4].metric("Repeat rate", f"{100*(per_customer >= 2).mean():.1f}%")
    k[5].metric("On time", f"{100*d.on_time.mean():.1f}%")
    weekly = summary(d, ["week", "band"])
    for col in ["orders", "margin_per_order", "on_time_pct"]:
        st.subheader(col.replace("_", " ").capitalize() + " by week")
        st.line_chart(weekly[col].unstack())
    st.dataframe(summary(d, ["city", "band"]))

with economics:
    st.subheader("Margin per order by hour (before night store cost)")
    st.bar_chart(d.groupby("hour").unit_margin.mean())
    st.subheader("Margin per order by city and band (after store cost)")
    st.dataframe(summary(d, ["city", "band"]).margin_per_order.unstack())
    st.subheader("Margin per order by city and hour (after store cost)")
    heat = d.groupby(["city", "hour"]).margin.mean().round(2).reset_index()
    st.altair_chart(alt.Chart(heat).mark_rect().encode(
        x="hour:O", y="city:N",
        color=alt.Color("margin:Q", scale=alt.Scale(scheme="redyellowgreen", domainMid=0)),
        tooltip=["city", "hour", "margin"]), width="stretch")
    st.subheader("Drill down: night stores in one city")
    city = st.selectbox("City to drill into", cities)
    x = d[(d.city == city) & (d.band == "night") & (d.week >= 9)]
    if x.empty:
        st.info("Select the night band and weeks 9–16.")
    else:
        t = x.groupby("store_id").agg(orders=("order_id", "size"), before_store=("unit_margin", "sum"))
        nights = 7 * (w2 - max(w1, 9) + 1)
        t["orders_per_night"] = t.orders / nights
        t["margin_per_order"] = (t.before_store - NIGHT_STORE_COST * nights) / t.orders
        t["breakeven_orders_per_night"] = NIGHT_STORE_COST / (t.before_store / t.orders)
        t["gap_to_breakeven"] = t.orders_per_night - t.breakeven_orders_per_night
        st.dataframe(t.drop(columns="before_store").round(2))
        st.caption("Store drill-down charges each store its own cost. With one experiment group selected, "
                   "it charges the full store cost to that group only.")

with experiment:
    st.caption("All assigned users, including those with no orders. Uses the city and week filters.")
    u = users[users.city.isin(cities)]
    weeks = range(max(w1, 9), w2 + 1)
    x = o[(o.band == "night") & o.week.isin(weeks) & o.customer_id.isin(u.customer_id)]
    if len(weeks) == 0 or u.empty:
        st.info("Select weeks from 9 onwards.")
    else:
        size = u.grp.value_counts()
        per_user = x.groupby("customer_id").size().reindex(u.customer_id, fill_value=0)
        stats = per_user.groupby(u.grp.values).agg(["mean", "var", "size"])
        t, c = stats.loc["free_delivery"], stats.loc["control"]
        diff = t["mean"] - c["mean"]
        half = 1.96 * (t["var"] / t["size"] + c["var"] / c["size"]) ** 0.5
        k = st.columns(3)
        k[0].metric("Night orders / user, free", f"{t['mean']:.3f}")
        k[1].metric("Night orders / user, control", f"{c['mean']:.3f}")
        k[2].metric("Lift", f"{100*diff/c['mean']:.1f}%")
        st.write(f"Difference: {diff:.3f} orders per user (95% CI {diff-half:.3f} to {diff+half:.3f})")
        w = x.groupby(["week", "grp"]).size().unstack(fill_value=0) / size
        st.subheader("Night orders per user by week: does the lift fade?")
        st.line_chart(w)

    day_orders = o[(o.band == "day") & o.week.between(1, 16) & o.customer_id.isin(u.customer_id)]
    dw = day_orders.groupby(["week", "grp"]).size().unstack(fill_value=0) / size
    st.subheader("Day orders per user by week: does free night delivery cannibalise day orders?")
    st.line_chart(dw)
    st.caption("Day orders look the same in both groups before and after launch (week 9): no sign of cannibalisation.")

with forecast:
    st.caption("Night orders, all cities. Level of the last 28 days times a day-of-week pattern. "
               "Assumes today's policy, including the waiver for half the users, continues.")
    series = daily(o)
    model_mape, naive_mape, test, pred = backtest(series)
    fc = fit_predict(series, 28)
    k = st.columns(3)
    k[0].metric("Next 28 days", f"{fc.sum():,.0f} orders")
    k[1].metric("Backtest error, model", f"{model_mape:.1f}%")
    k[2].metric("Backtest error, same day last week", f"{naive_mape:.1f}%")
    chart = pd.concat([series.rename("actual"), fc.rename("forecast")], axis=1)
    st.line_chart(chart)
