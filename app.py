import base64
import json
import math
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from ask import ask
from forecast import backtest, daily, fit_predict
from night import NIGHTS, STORE_COST, breakeven_kept, load, readout, simulate, weekly_lift

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
INK, MUTED = "#f2f2ee", "#989ca6"
NIGHT, DAY, FREE, CONTROL = "#4d7dff", "#c4cbd6", "#4d7dff", "#c4cbd6"   # blue is what is being studied, titanium what it is compared with
LOSS, GAIN = "#ff6b4f", "#c4cbd6"
BAND = alt.Scale(domain=["night", "day"], range=[NIGHT, DAY])
GROUP = alt.Scale(domain=["free_delivery", "control"], range=[FREE, CONTROL])
st.html(Path(__file__).with_name("style.css"))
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

def tiles(items):
    """A strip of numbers that wraps instead of shrinking. items: (label, value, note)."""
    st.html('<div class="strip">' + "".join(
        f'<div><div class="k">{a}</div><div class="v">{b}</div><div class="n">{c}</div></div>' for a, b, c in items) + "</div>")

def section(number, label, title):
    st.html(f'<div class="sec"><i>{number}</i>{label}</div><h2 class="h2">{title}</h2>')

def cards(items):
    st.html('<div class="cards">' + "".join(f'<div><div class="t">{a}</div><p>{b}</p></div>' for a, b in items) + "</div>")

def hour_ring(by_hour, center):
    """24-hour clock of margin per order: spokes point out for profit and in for loss."""
    point = lambda r, h: (220 + r * math.sin(math.radians(h * 15 + 7.5)), 220 - r * math.cos(math.radians(h * 15 + 7.5)))
    spokes = ""
    for h, v in by_hour.items():
        (x1, y1), (x2, y2) = point(132, h), point(132 + 0.6 * v, h)
        spokes += (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{LOSS if v < 0 else GAIN}" stroke-width="13" stroke-linecap="round"/>')
    marks = "".join(f'<text x="{220 + 210*math.sin(math.radians(h*15)):.0f}" y="{224 - 210*math.cos(math.radians(h*15)):.0f}" text-anchor="middle" font-size="12">{h:02d}</text>'
                    for h in (0, 6, 12, 18))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 440" fill="{MUTED}" font-family="JetBrains Mono, monospace">'
           f'<circle cx="220" cy="220" r="132" fill="none" stroke="#4a4c52"/>{spokes}{marks}'
           f'<text x="220" y="224" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-weight="800" font-size="36" letter-spacing="-1.5" fill="{INK}">{center}</text>'
           f'<text x="220" y="248" text-anchor="middle" font-size="12">PER NIGHT ORDER</text></svg>')
    # st.html strips inline SVG, so it goes in as an image
    return (f'<img class="ring" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}" '
            'alt="24-hour clock of margin per order. The hours from midnight to 4 AM lose money; every other hour with orders earns about 90 to 100 rupees.">')

def money_bars(rows):
    """Profit bars around a zero line, with each name and value on its own line so they can't collide. rows: (name, rupees)."""
    loss, gain = max([-v for _, v in rows] + [0]), max([v for _, v in rows] + [0])
    span = 100 / ((loss + gain) or 1)
    left = loss * span
    html = ""
    for name, v in rows:
        width = abs(v) * span
        start, color = (left - width, LOSS) if v < 0 else (left, GAIN)
        html += (f'<div class="row"><div class="head"><span>{name}</span><b>{lakh(v)}</b></div><div class="track">'
                 f'<div class="bar" style="left:{start:.2f}%;width:{width:.2f}%;background:{color}"></div><div class="tick" style="left:{left:.2f}%"></div></div></div>')
    st.html(f'<div class="bars">{html}</div>')

def fill_bars(plan):
    """Orders per store-night against the number needed to break even."""
    have = plan.orders / plan.stores / NIGHTS
    need = STORE_COST * plan.orders / plan.before_store
    scale = 100 / (max(have.max(), need.max()) * 1.08)
    html = "".join(
        f'<div class="row"><div class="head"><span>{c}</span><b>{have[c]:.0f} orders, needs {need[c]:.0f}</b></div><div class="track">'
        f'<div class="bar" style="left:0;width:{have[c]*scale:.2f}%;background:{NIGHT}"></div><div class="tick" style="left:{need[c]*scale:.2f}%"></div></div></div>'
        for c in have.sort_values(ascending=False).index)
    st.html(f'<div class="bars">{html}</div>')

def filters(key):
    """City and week controls, shown above the charts they change."""
    a, b = st.columns(2, gap="large")
    every = sorted(o.city.unique())
    picked = a.pills("City", every, selection_mode="multi", default=every, key=f"{key}_city")
    return a, b, picked, b.slider("Weeks (night delivery launched in week 9)", 1, 16, (9, 16), key=f"{key}_weeks")

def weekly_chart(df, col, title, color, scale, fmt):
    st.markdown(f"**{title}**")
    launch = alt.Chart(pd.DataFrame({"week": [9]})).mark_rule(color=MUTED, strokeDash=[6, 4]).encode(x="week:O")
    line = alt.Chart(df).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=60)).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0, labelOverlap=True)), y=alt.Y(f"{col}:Q", title=None),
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
        gain = total - base.profit.sum()
        tiles([("Night profit, 8 weeks", lakh(total), f"{lakh(gain)} against today"),
               ("Night orders", f"{orders:,.0f}", f"{100*(orders/base.orders.sum()-1):+.0f}% against today"),
               ("Profit per order", rs(total / orders) if orders else "–", "after store cost")])
        st.write("")
        money_bars(list(mine.profit.items()))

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

per_order = today.profit.sum() / today.orders.sum()
launched = o[o.week >= 9]
REPO = "https://github.com/Kavin-JS/Zippto-Night-Owl"
st.html(f"""
<div class="top"><span class="brand"><i>K</i>Kavin JS</span><span class="chip">India AI Open · Data Analyst</span></div>
<div class="hero"><div>
  <h1 class="name">Night <b>Owl</b></h1>
  <p class="verdict">Zippto's night delivery is losing money. Two moves bring it close to break-even.
    <span>End free night delivery, and stop running night stores that Hyderabad and Gurugram can't fill.</span></p>
  <div class="acts"><a href="{REPO}/blob/main/Zippto_report.pdf" target="_blank">Read the report ↗</a><a href="{REPO}" target="_blank">Code and SQL ↗</a></div>
</div>{hour_ring(launched.groupby("hour").margin.mean(), rs(per_order))}</div>""")
tiles([("Lost on nights", lakh(today.profit.sum())[1:], "8 weeks, 4 cities"),
       ("Each night order", rs(per_order), "after store cost"),
       ("Each day order", rs(launched[launched.band == "day"].margin.mean()), "for comparison"),
       ("With both moves", lakh(target.profit.sum()), f"{lakh(target_refunds.profit.sum())} after refunds")])
st.write("")

tabs = st.tabs(["Decision", "Dashboard", "Experiment", "12 answers", "Data quality", "Forecast", "Ask", "AI use"])
decision, dashboard, experiment, answers, quality, forecast, chat, ai = tabs

with decision:
    section("01", "The decision", "Two moves, and why they work")
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("What each move is worth")
        money_bars([("Today", today.profit.sum()), ("1. End free night delivery", no_waiver.profit.sum()),
                    ("2. Also stop nights in Hyderabad and Gurugram", target.profit.sum())])
        st.caption("Night profit over 8 weeks, before refunds. Move 1 assumes every user behaves like the control group, who always paid.")
    with b:
        st.subheader("Why: two cities can't fill their stores")
        fill_bars(no_waiver)
        st.caption("Orders per store per night if everyone pays the fee. The white line is what a store needs to cover its ₹2,300 nightly cost.")

    section("02", "Policy simulator", "Test your own plan")
    policy_simulator()

    need = {c: (breakeven_kept(no_waiver.loc[c], 2), breakeven_kept(no_waiver.loc[c], 1)) for c in ("Hyderabad", "Gurugram")}
    st.info(f"**The pilot's pass mark.** With the waiver gone, cutting Hyderabad from 4 night stores to 2 breaks even before refunds if the open stores keep "
            f"{100*need['Hyderabad'][0]:.0f}% of the closed stores' orders. Gurugram needs {100*need['Gurugram'][0]:.0f}%. "
            "How many orders really move is an assumption: no store closed during the data, which is why this needs a pilot.")

    section("03", "CFO memo", "What I would do")
    r = experiment_tables(sorted(o.city.unique()), 9, 16)[0]
    m = r.loc["Margin per user, all orders (₹)"]
    st.html('<div class="lead">End free night delivery now. Keep nights in Bengaluru and Mumbai. In Hyderabad and Gurugram, pilot 2 night stores '
            "instead of 4 for four weeks, and stop nights there if the pilot misses its pass mark.</div>")
    st.markdown("### Evidence")
    cards([
        ("Half-empty stores cause the loss", f"A night order earns about ₹49 before store cost but carries ₹70 of it. Hyderabad and Gurugram get about 23 orders per store-night "
         f"today and need about 37 at the full fee. They account for {lakh(today.profit[['Hyderabad', 'Gurugram']].sum())[1:]} of the {lakh(today.profit.sum())[1:]} loss."),
        ("Free delivery costs more than it brings in", f"It lifted night orders per user by 14.9% but cut margin by {rs(-m.Difference)} per user "
         f"(95% interval {rs(-m.high)} to {rs(-m.low)}). Ending it is worth {lakh(no_waiver.profit.sum() - today.profit.sum())[1:]} over 8 weeks."),
        ("It built no clear habit", "The lift fell from 36.6% in week 1 to 7.5% in week 7 and about zero in week 8. It did not clearly bring in more night customers.")])
    st.markdown("### Risks")
    cards([
        ("Break-even, not profit", f"Bengaluru and Mumbai come out {lakh(target.profit.sum())[1:]} ahead before refunds, but {lakh(target_refunds.profit.sum())[1:]} behind after them. Review weekly."),
        ("Fewer stores, longer trips", "Moving orders to fewer stores could hurt the 10-minute promise. No store closed during the data, so this needs a pilot."),
        ("Eight weeks is short", "There is no seasonality control, week 8 alone is noisy, and a small lasting lift can't be ruled out.")])

def summary(x, by):
    g = x.groupby(by)
    return pd.DataFrame({
        "orders": g.size(), "GMV": g.gmv.sum(), "AOV": g.gmv.mean(),
        "margin_per_order": g.margin.mean(), "on_time_pct": 100 * g.on_time.mean(),
    }).round(2)

with dashboard:
    section("01", "Explore", "Every number, filtered your way")
    a, b, cities, (w1, w2) = filters("dash")
    bands = a.pills("Hour band", ["night", "day"], selection_mode="multi", default=["night", "day"])
    groups = b.pills("Experiment group", ["free_delivery", "control"], selection_mode="multi", default=["free_delivery", "control"],
                     format_func={"free_delivery": "Free delivery", "control": "Control"}.get)
    refunds = b.checkbox("Deduct refunds from margin", False)
    d = o[o.city.isin(cities) & o.band.isin(bands) & o.week.between(w1, w2) & o.grp.isin(groups)].copy()
    if refunds:
        d["margin"] -= d.refund
        d["unit_margin"] -= d.refund
    if d.empty:
        st.warning("No orders match these filters.")
    else:
        per_customer = d.groupby("customer_id").size()
        tiles([("Orders", f"{len(d):,}", ""), ("GMV", f"₹{d.gmv.sum()/1e7:.2f} cr", ""), ("Average order value", f"₹{d.gmv.mean():.0f}", ""),
               ("Margin per order", rs(d.margin.mean()), "after store cost"), ("Repeat rate", f"{100*(per_customer >= 2).mean():.1f}%", "2 or more orders"),
               ("On time", f"{100*d.on_time.mean():.1f}%", "within the promise")])
        st.write("")
        weekly = summary(d, ["week", "band"]).reset_index()
        for col, (key, title, fmt) in zip(st.columns(3), [("orders", "Orders", ",.0f"), ("margin_per_order", "Margin per order (₹)", ",.2f"),
                                                          ("on_time_pct", "On time (%)", ".1f")]):
            with col:
                weekly_chart(weekly, key, title, "band", BAND, fmt)
        a, b = st.columns(2, gap="large")
        with a:
            st.markdown("**Margin per order by hour, before store cost (₹)**")
            hourly = d.groupby(["hour", "band"]).unit_margin.mean().reset_index()
            st.altair_chart(alt.Chart(hourly).mark_bar(cornerRadiusEnd=3).encode(
                x=alt.X("hour:O", title="Hour (IST)", axis=alt.Axis(labelAngle=0, labelOverlap=True)), y=alt.Y("unit_margin:Q", title=None),
                color=alt.Color("band:N", scale=BAND, legend=alt.Legend(orient="top", title=None)),
                tooltip=["hour:O", "band:N", alt.Tooltip("unit_margin:Q", format=".2f")]).properties(height=280), width="stretch")
        with b:
            st.markdown("**Margin per order by city and hour, after store cost (₹)**")
            heat = d.groupby(["city", "hour"]).margin.mean().round(2).reset_index()
            st.altair_chart(alt.Chart(heat).mark_rect(stroke="#0a0b0e", strokeWidth=1).encode(
                x=alt.X("hour:O", title="Hour (IST)", axis=alt.Axis(labelAngle=0, labelOverlap=True)), y=alt.Y("city:N", title=None),
                color=alt.Color("margin:Q", title=None, scale=alt.Scale(domain=[-120, 0, 120], range=["#ff6b4f", "#26282e", "#c4cbd6"], clamp=True, interpolate="rgb"), legend=alt.Legend(orient="bottom")),
                tooltip=["city", "hour", "margin"]).properties(height=280), width="stretch")
        st.markdown("**City and hour band**")
        st.dataframe(summary(d, ["city", "band"]).reset_index().rename(columns=NAMES).style.format(
            {"Orders": "{:,}", "GMV (₹)": "{:,.0f}", "AOV (₹)": "{:.2f}", "Margin per order (₹)": "{:.2f}", "On time (%)": "{:.1f}"}), width="stretch", hide_index=True)

        section("02", "Drill-down", "Night stores in one city")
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
    section("01", "Free delivery against control", "Did free night delivery pay for itself?")
    _, _, cities, (w1, w2) = filters("exp")
    u = users[users.city.isin(cities)]
    weeks = range(max(w1, 9), w2 + 1)
    if len(weeks) == 0 or u.empty:
        st.info("Select at least one city and weeks from 9 onwards.")
    else:
        r, lift = experiment_tables(cities, weeks[0], weeks[-1])
        f, m = r.loc["Frequency: night orders per user"], r.loc["Margin per user, all orders (₹)"]
        tiles([("Night orders per user, free", f"{f['Free delivery']:.3f}", ""), ("Night orders per user, control", f"{f.Control:.3f}", ""),
               ("Lift in orders", f"{100*f.Difference/f.Control:+.1f}%", "free against control"), ("Margin per user", rs(m.Difference), "free against control")])
        size = u.grp.value_counts()
        st.table(pd.DataFrame({
            "Control": r.Control.map("{:,.2f}".format), "Free": r["Free delivery"].map("{:,.2f}".format),
            "Difference (95% interval)": [f"{x:+.2f} ({lo:.2f} to {hi:.2f})" for x, lo, hi in zip(r.Difference, r.low, r.high)],
            "Clear?": ["Yes" if lo > 0 or hi < 0 else "No" for lo, hi in zip(r.low, r.high)]}))
        st.caption(f"{size['free_delivery']:,} free-delivery and {size['control']:,} control users, including those who never ordered. "
                   "Margin is after refunds and before store cost. The pre-launch row should show no clear difference: that is the randomisation check. "
                   "Night AOV treats orders as independent, so its interval is slightly narrow.")
        section("02", "Novelty check", "The lift fades week by week")
        enc = alt.X("week:O", title="Week since launch", axis=alt.Axis(labelAngle=0))
        band = alt.Chart(lift).mark_rule(color=FREE, strokeWidth=2, opacity=0.6).encode(x=enc, y=alt.Y("low:Q", title="Lift in night orders per user (%)"), y2="high:Q")
        dots = alt.Chart(lift).mark_circle(color=FREE, size=110, opacity=1).encode(x=enc, y="lift:Q", tooltip=[
            "week:O", *[alt.Tooltip(f"{c}:Q", format=".1f") for c in ("lift", "low", "high")]])
        st.altair_chart((zero_line() + band + dots).properties(height=300), width="stretch")
        st.caption("Dots are the weekly lift over control, bars the 95% interval. An interval that crosses zero means no clear lift that week.")

        section("03", "Bonus: cannibalisation", "Do night users order more during the day?")
        dw = o[(o.band == "day") & o.customer_id.isin(u.customer_id)].groupby(["week", "grp"]).size().rename("orders").reset_index()
        dw["per_user"] = dw.orders / dw.grp.map(size)
        weekly_chart(dw, "per_user", "Day orders per user, by group", "grp", GROUP, ".3f")
        st.caption("No. Day orders look the same in both groups before and after launch, so free night delivery neither adds to nor eats into them.")

        section("04", "Limits", "Could this result be wrong?")
        st.markdown("- **Average hides the trend.** About half of the extra orders over 8 weeks came in the first two.\n"
                    "- **Week 8 is one week.** Its interval includes both a small loss and a small gain.\n"
                    "- **Several measures are tested at once.** The orders and margin results are far from chance, but a single borderline row should not drive a decision.\n"
                    "- **Eight weeks can't show** seasonality, or what users do when a perk they already have is taken away.")

with answers:
    section("01", "Answer table", "The 12 business questions")
    st.caption("Night is 00:00 to 04:00 IST. Since launch means from 28 September 2026. Each query runs on the tables built by analysis.sql, "
               "and crosscheck.py gets the same 12 answers in pandas without using the SQL.")
    for i, a in enumerate(facts["answers"], 1):
        q, s = st.columns([2, 3], gap="large")
        q.markdown(f"**{i}. {a['question']}**\n\n{a['answer']}")
        s.code(a["sql"], language="sql", wrap_lines=True)

with quality:
    n = facts["quality"]
    section("01", "Cleaning log", "What was wrong with the data")
    tiles([("Raw rows", f"{n['raw']:,}", ""), ("Clean delivered orders", f"{n['clean']:,}", ""),
           ("Night share, UTC left unfixed", f"{n['night_share_without_utc_fix']:.1f}%", f"correct: {n['night_share']:.1f}%")])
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
    section("02", "Unit economics", "How margin is built")
    st.code("22% × (GMV − discount) + delivery fee\n  − rider cost for that hour\n  − ₹7 packaging\n  − ₹2,300 per night store per night, including nights with no orders", language=None)

with forecast:
    section("01", "Bonus: forecast", "Night orders, next 4 weeks")
    series = daily(o)
    model_mape, naive_mape, test, pred = backtest(series)
    fc = fit_predict(series, 28)
    tiles([("Next 28 days", f"{fc.sum():,.0f}", "night orders"), ("Model error", f"{model_mape:.1f}%", "on the last 14 days"),
           ("Copying last week", f"{naive_mape:.1f}%", "error on the same days")])
    chart = pd.concat([series.rename("orders").to_frame().assign(kind="actual"), fc.rename("orders").to_frame().assign(kind="forecast")])
    st.altair_chart(alt.Chart(chart.reset_index(names="date")).mark_line(strokeWidth=2).encode(
        x=alt.X("date:T", title=None), y=alt.Y("orders:Q", title="Night orders per day"),
        color=alt.Color("kind:N", scale=alt.Scale(domain=["actual", "forecast"], range=[NIGHT, DAY]), legend=alt.Legend(orient="top", title=None)),
        tooltip=["date:T", "kind:N", alt.Tooltip("orders:Q", format=",.0f")]).properties(height=340), width="stretch")
    st.caption("The last 28 days' average times a day-of-week pattern, tested on the last 14 days. It is only slightly better than copying last week. "
               "It assumes today's policy, including the waiver for half the users, continues.")

with chat:
    section("01", "Bonus: ask the data", "Ask a question, see the SQL")
    st.caption("Reads your question by keyword, writes SQL and runs it on the cleaned orders. There is no language model behind it, so it can't make up a number. "
               "It covers orders, GMV, AOV, margin, on-time, refund rate and repeat rate, by city, store, hour, week, band or group.")
    ask_box()

with ai:
    section("01", "AI judgment", "Where AI helped, and where it was wrong")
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
