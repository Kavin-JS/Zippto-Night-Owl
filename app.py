import json

import altair as alt
import pandas as pd
import streamlit as st

from ask import ask
from forecast import backtest, daily, fit_predict
from night import NIGHTS, STORE_COST, breakeven_kept, load, readout, simulate, weekly_lift

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
NIGHT, DAY, FREE, CONTROL, LOSS, MUTED = "#c98500", "#3987e5", "#00a888", "#9887ef", "#dc3c3d", "#a5add0"
BAND = alt.Scale(domain=["night", "day"], range=[NIGHT, DAY])
GROUP = alt.Scale(domain=["free_delivery", "control"], range=[FREE, CONTROL])
NAMES = {"city": "City", "band": "Band", "week": "Week", "hour": "Hour", "grp": "Group", "store_id": "Store", "orders": "Orders", "customers": "Customers",
         "GMV": "GMV (₹)", "gmv": "GMV (₹)", "net_gmv": "Net GMV (₹)", "AOV": "AOV (₹)", "aov": "AOV (₹)", "margin_per_order": "Margin per order (₹)",
         "on_time_pct": "On time (%)", "refund_pct": "Refund rate (%)", "repeat_pct": "Repeat rate (%)", "orders_per_night": "Orders per night",
         "breakeven_orders_per_night": "Break-even orders per night", "gap_to_breakeven": "Gap to break-even"}
lakh = lambda x: f"{'−' if x < 0 else '+'}₹{abs(x)/1e5:.2f} lakh"
rs = lambda x: f"{'−' if x < 0 else ''}₹{abs(x):,.2f}"

# Shared by every visitor and never modified below (filters work on a copy)
o, stores, users = st.cache_resource(load)()
nights_only = st.cache_resource(lambda: o[(o.band == "night") & (o.week >= 9)])()

@st.cache_data
def experiment_tables(cities, w1, w2):
    u = users[users.city.isin(cities)]
    return readout(o, u, range(w1, w2 + 1)), weekly_lift(o, u, range(w1, w2 + 1))

facts = st.cache_data(lambda: json.load(open("facts.json", encoding="utf-8")))()

def zero_line():
    return alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=MUTED).encode(y="y:Q")

def money_bars(df, name, height):
    """Horizontal profit bars, red for a loss and green for a gain, with the value written at the end."""
    df = df.assign(label=df.profit.map(lakh), lakh=df.profit / 1e5)
    pad = max(abs(df.lakh).max() * 0.35, 0.5)
    x = alt.X("lakh:Q", title="₹ lakh over 8 weeks", scale=alt.Scale(domain=[min(df.lakh.min(), 0) - pad, max(df.lakh.max(), 0) + pad]))
    y = alt.Y(f"{name}:N", sort=None, title=None, axis=alt.Axis(labelLimit=320))
    tip = [f"{name}:N", alt.Tooltip("label:N", title="Night profit")]
    bars = alt.Chart(df).mark_bar(size=22, cornerRadiusEnd=4).encode(
        x=x, y=y, color=alt.condition("datum.lakh < 0", alt.value(LOSS), alt.value(FREE)), tooltip=tip)
    text = lambda side, dx, test: alt.Chart(df).transform_filter(test).mark_text(align=side, dx=dx, color="#f5efdc", fontSize=13).encode(
        x=x, y=y, text="label:N")
    rule = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=MUTED).encode(x="x:Q")
    st.altair_chart((bars + text("right", -6, "datum.lakh < 0") + text("left", 6, "datum.lakh >= 0") + rule).properties(height=height), width="stretch")

def weekly_chart(df, col, title, color, scale, fmt):
    st.markdown(f"**{title}**")
    launch = alt.Chart(pd.DataFrame({"week": [9]})).mark_rule(color=MUTED, strokeDash=[6, 4]).encode(x="week:O")
    line = alt.Chart(df).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=60)).encode(
        x=alt.X("week:O", title="Week (night launch = 9)", axis=alt.Axis(labelAngle=0)), y=alt.Y(f"{col}:Q", title=None),
        color=alt.Color(f"{color}:N", scale=scale, legend=alt.Legend(orient="top", title=None)),
        tooltip=["week:O", f"{color}:N", alt.Tooltip(f"{col}:Q", format=fmt)])
    st.altair_chart((launch + line if 9 in set(df.week) else line).properties(height=260), width="stretch")

today = simulate(nights_only, users, stores)
no_waiver = simulate(nights_only, users, stores, "none")
EXIT = {"Bengaluru": 4, "Mumbai": 4, "Gurugram": 0, "Hyderabad": 0}
target = simulate(nights_only, users, stores, "none", EXIT)
target_refunds = simulate(nights_only, users, stores, "none", EXIT, refunds=True)

@st.fragment  # reruns on its own, so its controls respond quickly
def policy_simulator():
    left, right = st.columns([2, 3], gap="large")
    with left:
        waiver = st.radio("Who gets free night delivery?", ["none", "half", "all"], horizontal=True,
                          format_func={"none": "Nobody", "half": "Half (today)", "all": "Everyone"}.get)
        c1, c2 = st.columns(2)
        plan = {c: (c1 if i % 2 == 0 else c2).slider(f"{c} night stores", 0, 4, 4 if c in ("Bengaluru", "Mumbai") else 2)
                for i, c in enumerate(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])}
        kept = st.slider("Orders kept when a store closes (moved to one still open)", 0, 100, 75, format="%d%%") / 100
        cost = st.slider("Store cost per night (₹)", 1000, 3000, STORE_COST, 100)
        minus_refunds = st.checkbox("Deduct refunds", False, key="plan_refunds")
    with right:
        mine = simulate(nights_only, users, stores, waiver, plan, kept, cost, minus_refunds)
        base = simulate(nights_only, users, stores, refunds=minus_refunds)
        total, orders = mine.profit.sum(), mine.orders.sum()
        k = st.columns(3)
        k[0].metric("Night profit, ₹ lakh", f"{total/1e5:+.2f}", f"{(total - base.profit.sum())/1e5:+.2f} vs today")
        k[1].metric("Night orders", f"{orders:,.0f}", f"{100*(orders/base.orders.sum()-1):+.0f}% vs today")
        k[2].metric("Profit per order", rs(total / orders) if orders else "–")
        money_bars(mine.rename_axis("city").reset_index()[["city", "profit"]], "city", 220)

@st.fragment  # reruns on its own, so its controls respond quickly
def ask_box():
    examples = ["Which city loses the most money at night?", "Night repeat rate by city", "On-time by hour in Bangalore, weeks 10 to 12", "Average order value night vs day"]
    picked = st.pills("Try one", examples)
    with st.form("ask", border=False):
        typed = st.text_input("Your question", placeholder="Margin by store in Mumbai at night")
        sent = st.form_submit_button("Ask")
    question = typed if sent and typed.strip() else picked
    if question:
        result = ask(question, o)
        if result is None:
            st.warning("I can't answer that from the orders table. Try a measure such as margin, orders or refund rate, with a city, week or hour.")
        else:
            sql, name, table = result
            st.markdown(f"**{question}**")
            if table.shape == (1, 1):
                v = table.iloc[0, 0]
                st.metric(NAMES.get(name, name), "No matching orders" if pd.isna(v) else f"{v:,.2f}".removesuffix(".00"))
            else:
                st.dataframe(table.rename(columns=NAMES).style.format(precision=2, thousands=","), hide_index=True)
            st.code(sql, language="sql")
            st.caption("Weeks 9–16 (since launch) unless you name weeks or say “overall”. Margin is after store cost and before refunds.")

st.title("Night delivery is losing money. Two moves bring it close to break-even.")
st.markdown(f"Zippto ran midnight to 4 AM delivery for 8 weeks and lost **{lakh(today.profit.sum())[1:]}** on it: "
            f"**{rs(today.profit.sum()/today.orders.sum())} per night order**, against **₹97.17 earned** on a day order. "
            "The orders themselves make money. Half-empty stores and free delivery are what sink it.")

tabs = st.tabs(["Decision", "Dashboard", "Experiment", "12 answers", "Data quality", "Forecast", "Ask the data", "AI judgment"])
decision, dashboard, experiment, answers, quality, forecast, chat, ai = tabs

with st.sidebar:
    st.header("Filters")
    st.caption("The Dashboard tab uses all of these. The Experiment tab uses city and week. Other tabs use the full data.")
    cities = st.multiselect("City", sorted(o.city.unique()), sorted(o.city.unique()))
    bands = st.multiselect("Hour band", ["day", "night"], ["day", "night"])
    w1, w2 = st.slider("Week (9 = night launch, 28 Sep)", 1, 16, (9, 16))
    groups = st.multiselect("Experiment group", ["control", "free_delivery"], ["control", "free_delivery"])
    refunds = st.checkbox("Deduct refunds from margin", False)

with decision:
    st.subheader("What each move is worth")
    money_bars(pd.DataFrame({
        "plan": ["Today", "1. End the free-delivery waiver", "2. Also close Hyderabad and Gurugram nights"],
        "profit": [today.profit.sum(), no_waiver.profit.sum(), target.profit.sum()]}), "plan", 190)
    st.caption("Night profit over 8 weeks, before refunds. “End the waiver” applies the control group's behaviour to every user. "
               f"After refunds the last plan is still at {lakh(target_refunds.profit.sum())}, so this is break-even, not a profit centre.")

    st.divider()
    st.subheader("Test your own plan")
    policy_simulator()

    need = {c: (breakeven_kept(no_waiver.loc[c], 2), breakeven_kept(no_waiver.loc[c], 1)) for c in ("Hyderabad", "Gurugram")}
    st.info(f"**The pilot's pass mark.** With the waiver gone, cutting Hyderabad from 4 night stores to 2 breaks even before refunds if the open stores keep "
            f"{100*need['Hyderabad'][0]:.0f}% of the closed stores' orders. Gurugram needs {100*need['Gurugram'][0]:.0f}%. "
            "How many orders really move is an assumption: no store closed during the data, which is why this needs a pilot.")

    st.divider()
    st.subheader("Memo to the CFO")
    r = experiment_tables(sorted(o.city.unique()), 9, 16)[0]
    m = r.loc["Margin per user, all orders (₹)"]
    st.markdown(f"""
**Decision.** End the free-delivery waiver now. Keep night delivery in Bengaluru and Mumbai. In Hyderabad and Gurugram, pilot 2 night stores
instead of 4 for four weeks, and close the city's nights if it misses the pass mark above.

**Evidence**
1. **Nights lose money because stores sit empty.** A night order earns about ₹49 before store cost and carries ₹70 of it.
   Hyderabad and Gurugram get about 23 orders per store-night and need about 37 at the full fee. They lose {lakh(today.profit[["Hyderabad", "Gurugram"]].sum())[1:]} of the {lakh(today.profit.sum())[1:]}.
2. **The waiver costs more than it brings in.** It lifted night orders per user by 14.9%, but cut margin by {rs(-m.Difference)} per user
   (95% interval {rs(-m.high)} to {rs(-m.low)}). Ending it is worth {lakh(no_waiver.profit.sum() - today.profit.sum())} over 8 weeks.
3. **It did not build a habit.** The lift fell from 36.6% in week 1 to 7.5% in week 7 and about zero in week 8, and the waiver did not clearly bring in more night customers.

**Risks**
- Bengaluru and Mumbai are close to break-even before refunds and below it after them ({lakh(target_refunds.profit.sum())} together). Review them weekly.
- Moving orders to fewer stores means longer trips, which could hurt the 10-minute promise.
- Eight weeks, no seasonality control, and week 8 alone is noisy: a small lasting lift can't be ruled out.
""")

d = o[o.city.isin(cities) & o.band.isin(bands) & o.week.between(w1, w2) & o.grp.isin(groups)].copy()
if refunds:
    d["margin"] -= d.refund
    d["unit_margin"] -= d.refund

def summary(x, by):
    g = x.groupby(by)
    return pd.DataFrame({
        "orders": g.size(), "GMV": g.gmv.sum(), "AOV": g.gmv.mean(),
        "margin_per_order": g.margin.mean(), "on_time_pct": 100 * g.on_time.mean(),
    }).round(2)

with dashboard:
    if d.empty:
        st.warning("No orders match these filters.")
    else:
        per_customer = d.groupby("customer_id").size()
        k = st.columns(6)
        k[0].metric("Orders", f"{len(d):,}")
        k[1].metric("GMV", f"₹{d.gmv.sum()/1e7:.2f} cr")
        k[2].metric("AOV", f"₹{d.gmv.mean():.0f}")
        k[3].metric("Margin / order", rs(d.margin.mean()))
        k[4].metric("Repeat rate", f"{100*(per_customer >= 2).mean():.1f}%")
        k[5].metric("On time", f"{100*d.on_time.mean():.1f}%")
        weekly = summary(d, ["week", "band"]).reset_index()
        for col, (key, title, fmt) in zip(st.columns(3), [("orders", "Orders", ",.0f"), ("margin_per_order", "Margin per order (₹)", ",.2f"),
                                                          ("on_time_pct", "On time (%)", ".1f")]):
            with col:
                weekly_chart(weekly, key, title, "band", BAND, fmt)
        a, b = st.columns(2, gap="large")
        with a:
            st.markdown("**Margin per order by hour, before store cost (₹)**")
            hourly = d.groupby(["hour", "band"]).unit_margin.mean().reset_index()
            st.altair_chart(alt.Chart(hourly).mark_bar(size=18, cornerRadiusEnd=4).encode(
                x=alt.X("hour:O", title="Hour (IST)", axis=alt.Axis(labelAngle=0)), y=alt.Y("unit_margin:Q", title=None),
                color=alt.Color("band:N", scale=BAND, legend=alt.Legend(orient="top", title=None)),
                tooltip=["hour:O", "band:N", alt.Tooltip("unit_margin:Q", format=".2f")]).properties(height=280), width="stretch")
        with b:
            st.markdown("**Margin per order by city and hour, after store cost (₹)**")
            heat = d.groupby(["city", "hour"]).margin.mean().round(2).reset_index()
            st.altair_chart(alt.Chart(heat).mark_rect(stroke="#0e1430", strokeWidth=2).encode(
                x=alt.X("hour:O", title="Hour (IST)", axis=alt.Axis(labelAngle=0)), y=alt.Y("city:N", title=None),
                color=alt.Color("margin:Q", title=None, scale=alt.Scale(domain=[-120, 0, 120], range=["#dc3c3d", "#383838", "#338ced"], clamp=True)),
                tooltip=["city", "hour", "margin"]).properties(height=280), width="stretch")
        st.markdown("**City and hour band**")
        st.dataframe(summary(d, ["city", "band"]).reset_index().rename(columns=NAMES).style.format(
            {"Orders": "{:,}", "GMV (₹)": "{:,.0f}", "AOV (₹)": "{:.2f}", "Margin per order (₹)": "{:.2f}", "On time (%)": "{:.1f}"}), width="stretch", hide_index=True)

        st.subheader("Drill down: night stores in one city")
        city = st.selectbox("City to drill into", cities)
        x = d[(d.city == city) & (d.band == "night") & (d.week >= 9)]
        if x.empty:
            st.info("Select the night band and weeks 9–16.")
        else:
            t = x.groupby("store_id").agg(orders=("order_id", "size"), before_store=("unit_margin", "sum"))
            nights = 7 * (w2 - max(w1, 9) + 1)
            t["orders_per_night"] = t.orders / nights
            t["margin_per_order"] = (t.before_store - STORE_COST * nights) / t.orders
            t["breakeven_orders_per_night"] = STORE_COST / (t.before_store / t.orders)
            t["gap_to_breakeven"] = t.orders_per_night - t.breakeven_orders_per_night
            st.dataframe(t.drop(columns="before_store").reset_index().rename(columns=NAMES).style.format(precision=2, thousands=","), width="stretch", hide_index=True)
            st.caption("Each store is charged its own cost. With one experiment group selected, that group carries the full store cost.")

with experiment:
    st.subheader("Did free night delivery pay for itself?")
    u = users[users.city.isin(cities)]
    weeks = range(max(w1, 9), w2 + 1)
    if len(weeks) == 0 or u.empty:
        st.info("Select at least one city and weeks from 9 onwards.")
    else:
        r, lift = experiment_tables(cities, weeks[0], weeks[-1])
        f, m = r.loc["Frequency: night orders per user"], r.loc["Margin per user, all orders (₹)"]
        k = st.columns(4)
        k[0].metric("Night orders / user, free", f"{f['Free delivery']:.3f}")
        k[1].metric("Night orders / user, control", f"{f.Control:.3f}")
        k[2].metric("Lift", f"{100*f.Difference/f.Control:.1f}%")
        k[3].metric("Margin per user, free vs control", rs(m.Difference))
        size = u.grp.value_counts()
        table = r.reset_index(names="Measure")
        table["Clear difference?"] = ["Yes" if lo > 0 or hi < 0 else "No" for lo, hi in zip(r.low, r.high)]
        st.dataframe(table.rename(columns={"low": "95% low", "high": "95% high"}).round(3), width="stretch", hide_index=True)
        st.caption(f"{size['free_delivery']:,} free-delivery and {size['control']:,} control users, including those who never ordered. "
                   "Margin is after refunds and before store cost. The pre-launch row should show no clear difference: that is the randomisation check. "
                   "Night AOV treats orders as independent, so its interval is slightly narrow.")
        st.subheader("Novelty check: the lift fades week by week")
        enc = alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0))
        band = alt.Chart(lift).mark_rule(color=FREE, strokeWidth=2, opacity=0.6).encode(x=enc, y=alt.Y("low:Q", title="Lift in night orders per user (%)"), y2="high:Q")
        dots = alt.Chart(lift).mark_circle(color=FREE, size=110, opacity=1).encode(x=enc, y="lift:Q", tooltip=[
            "week:O", *[alt.Tooltip(f"{c}:Q", format=".1f") for c in ("lift", "low", "high")]])
        st.altair_chart((zero_line() + band + dots).properties(height=300), width="stretch")
        st.caption("Dots are the weekly lift over control, bars the 95% interval. An interval that crosses zero means no clear lift that week.")

        st.subheader("Do night users order more during the day?")
        dw = o[(o.band == "day") & o.customer_id.isin(u.customer_id)].groupby(["week", "grp"]).size().rename("orders").reset_index()
        dw["per_user"] = dw.orders / dw.grp.map(size)
        weekly_chart(dw, "per_user", "Day orders per user, by group", "grp", GROUP, ".3f")
        st.caption("No. Day orders look the same in both groups before and after launch, so free night delivery neither adds to nor eats into them.")

        st.subheader("Could this result be wrong?")
        st.markdown("- **Average hides the trend.** About half of the extra orders over 8 weeks came in the first two.\n"
                    "- **Week 8 is one week.** Its interval includes both a small loss and a small gain.\n"
                    "- **Several measures are tested at once.** The orders and margin results are far from chance, but a single borderline row should not drive a decision.\n"
                    "- **Eight weeks can't show** seasonality, or what users do when a perk they already have is taken away.")

with answers:
    st.subheader("The 12 business questions")
    st.caption("Night is 00:00 to 04:00 IST. Since launch means from 28 September 2026. Each query runs on the tables built by analysis.sql, "
               "and crosscheck.py gets the same 12 answers in pandas without using the SQL.")
    for i, a in enumerate(facts["answers"], 1):
        q, s = st.columns([2, 3], gap="large")
        q.markdown(f"**{i}. {a['question']}**\n\n{a['answer']}")
        s.code(a["sql"], language="sql", wrap_lines=True)

with quality:
    n = facts["quality"]
    st.subheader("What was wrong with the data, and what I did")
    k = st.columns(3)
    k[0].metric("Raw rows", f"{n['raw']:,}")
    k[1].metric("Clean delivered orders", f"{n['clean']:,}")
    k[2].metric("Night share, UTC left unfixed", f"{n['night_share_without_utc_fix']:.1f}%")
    st.markdown(f"The time-zone fix matters most. Left alone, night orders would look like {n['night_share_without_utc_fix']:.1f}% of orders instead of {n['night_share']:.1f}%.")
    st.table(pd.DataFrame([
        ("UTC and IST timestamps mixed", n["utc"], "Added 5h30 to rows ending in Z", "Night orders land in the day band, and day orders in the night band"),
        ("City spellings", n["city"], "Mapped Bombay, BLR, Gurgaon, hyd and others to 4 cities", "City totals split across several names"),
        ("Duplicate rows", n["duplicates"], "Kept one row per order ID and status", "Orders and GMV counted twice"),
        ("Test orders", n["tests"], "Removed", "Fake orders counted as sales"),
        ("Cancelled orders", n["cancelled"], "Excluded", "Orders that earned nothing counted as sales"),
        ("Refunds as negative rows", n["refunds"], "Linked to the parent order and its time", "A night order refunded by day counted as a day refund"),
    ], columns=["Issue", "Raw rows affected", "Fix", "What goes wrong without it"]).set_index("Issue").style.format({"Raw rows affected": "{:,}"}))
    st.caption("Issues overlap, so the rows do not add up to the difference between raw and clean.")
    st.subheader("How margin is built")
    st.code("22% × (GMV − discount) + delivery fee\n  − rider cost for that hour\n  − ₹7 packaging\n  − ₹2,300 per night store per night, including nights with no orders", language=None)

with forecast:
    st.subheader("Night orders, next 4 weeks")
    series = daily(o)
    model_mape, naive_mape, test, pred = backtest(series)
    fc = fit_predict(series, 28)
    k = st.columns(3)
    k[0].metric("Next 28 days", f"{fc.sum():,.0f} orders")
    k[1].metric("Backtest error, model", f"{model_mape:.1f}%")
    k[2].metric("Backtest error, same day last week", f"{naive_mape:.1f}%")
    chart = pd.concat([series.rename("orders").to_frame().assign(kind="actual"), fc.rename("orders").to_frame().assign(kind="forecast")])
    st.altair_chart(alt.Chart(chart.reset_index(names="date")).mark_line(strokeWidth=2).encode(
        x=alt.X("date:T", title=None), y=alt.Y("orders:Q", title="Night orders per day"),
        color=alt.Color("kind:N", scale=alt.Scale(domain=["actual", "forecast"], range=[NIGHT, DAY]), legend=alt.Legend(orient="top", title=None)),
        tooltip=["date:T", "kind:N", alt.Tooltip("orders:Q", format=",.0f")]).properties(height=340), width="stretch")
    st.caption("The last 28 days' average times a day-of-week pattern, tested on the last 14 days. It is only slightly better than copying last week. "
               "It assumes today's policy, including the waiver for half the users, continues.")

with chat:
    st.subheader("Ask the data")
    st.caption("Reads your question by keyword, writes SQL and runs it on the cleaned orders. There is no language model behind it, so it can't make up a number. "
               "It covers orders, GMV, AOV, margin, on-time, refund rate and repeat rate, by city, store, hour, week, band or group.")
    ask_box()

with ai:
    st.subheader("Where AI helped, and where it was wrong")
    st.markdown("""
I used an AI assistant to profile the data, write the SQL, the experiment analysis and this dashboard, and draft the report.

**What it got wrong**
- **Refund sign.** Its first pandas cross-check flipped the sign on refunds, giving wrong net GMV and negative refund rates. Comparing it with the SQL exposed it.
- **Ambiguous join.** Its first data script failed when two CSV files shared a column name. Table aliases fixed it.
- **A crash in this dashboard.** Choosing only pre-launch weeks broke the Experiment tab. Testing the filters found it.

**How it was checked**
- `crosscheck.py` recomputes all 12 answers in pandas without reusing the SQL, and they match.
- `analysis.sql` checks for duplicates that disagree and cities that were not mapped. Both return 0.
- `night.py` checks that the policy simulator gives the same night margin as answer 6 when nothing is changed.

**Where AI is not used.** “Ask the data” runs plain SQL with no language model, because a wrong number would be worse than no answer.
""")
    st.markdown("[Code and SQL on GitHub](https://github.com/Kavin-JS/Zippto-Night-Owl) · "
                "[Full report (PDF)](https://github.com/Kavin-JS/Zippto-Night-Owl/blob/main/Zippto_report.pdf)")
