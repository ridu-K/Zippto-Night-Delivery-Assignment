"""Zippto Night Owl dashboard. Run from the repo root: streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, plotly.graph_objects as go, streamlit as st
sys.path.insert(0, str(Path(__file__).parent)); from ask import parse
ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#8a8a8a"
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    d = pd.read_parquet(ROOT/"dashboard.parquet")
    for c in ("city", "store_id", "band", "experiment_group"): d[c] = d[c].astype("category")
    d["hour_band"] = pd.cut(d.hr, [-1, 3, 11, 16, 21, 23], labels=["00-04 night", "06-12", "12-17", "17-22", "22-24"]).astype(str)
    return d, pd.read_parquet(ROOT/"assigned.parquet")
df, assigned = load()
WEEK = {w: f"W{w} ({(pd.Timestamp('2026-08-03')+pd.Timedelta(weeks=w-1)):%d %b})" for w in range(1, 17)}
GROUP = {"free_delivery": "Free delivery", "control": "Control"}
METRICS = ["Orders", "GMV (Rs)", "Net GMV (Rs)", "AOV (Rs)", "Margin per order (Rs)", "Repeat rate %", "On-time %", "Refund rate %"]

def summary(d, by=None):
    g = d.assign(_="All").groupby(by or "_", observed=True)
    o = g.agg(Orders=("gmv", "size"), gmv=("gmv", "sum"), ref=("refund_amount", "sum"), cm=("cm", "sum"), ot=("on_time", "mean"))
    n = d.assign(_="All").groupby([by or "_", "customer_id"], observed=True).size()
    rep = (n >= 2).groupby(level=0, observed=True).mean()*100
    return pd.DataFrame({"Orders": o.Orders, "GMV (Rs)": o.gmv, "Net GMV (Rs)": o.gmv-o.ref, "AOV (Rs)": o.gmv/o.Orders, "Margin per order (Rs)": o.cm/o.Orders,
                         "Repeat rate %": rep, "On-time %": o.ot*100, "Refund rate %": 100*o.ref/o.gmv})
FMT = {"Orders": "{:,.0f}", "GMV (Rs)": "{:,.0f}", "Net GMV (Rs)": "{:,.0f}", "AOV (Rs)": "{:,.2f}", "Margin per order (Rs)": "{:,.2f}", "Repeat rate %": "{:.1f}", "On-time %": "{:.1f}", "Refund rate %": "{:.2f}"}
def bar(s, title):
    f = go.Figure(go.Bar(x=[str(i) for i in s.index], y=s.values, marker_color=BLUE, hovertemplate="%{x}: %{y:,.2f}<extra></extra>"))
    f.update_layout(title=title, height=340, margin=dict(l=10, r=10, t=45, b=10), bargap=.4, xaxis_type="category"); return f

st.title("Zippto Night Owl")
st.caption("Delivered orders after cleaning, in IST. Night is 00:00 to 04:00. Launch was 28 Sep 2026 (week 9).")
a, b, c, d_ = st.columns([1.2, 1.4, 1.6, 1.2])
city = a.multiselect("City", sorted(df.city.cat.categories), placeholder="All cities")
hb = b.multiselect("Hour band", sorted(df.hour_band.unique()), placeholder="All hours")
wk = c.select_slider("Weeks", options=list(range(1, 17)), value=(9, 16), format_func=WEEK.get)
grp = d_.multiselect("Experiment group", list(GROUP), format_func=GROUP.get, placeholder="Both groups")
f = df[df.week_no.between(*wk)]
if city: f = f[f.city.isin(city)]
if hb: f = f[f.hour_band.isin(hb)]
if grp: f = f[f.experiment_group.isin(grp)]
t1, t2, t3, t4 = st.tabs(["Overview", "Drill-down", "Experiment", "Ask the data"])

with t1:
    if f.empty: st.info("No orders match these filters. Night orders exist only from week 9.")
    else:
        k = summary(f).iloc[0]
        for col, m in zip(st.columns(4)+st.columns(4), METRICS):
            v = k[m]; col.metric(m, f"{v/1e7:,.2f} crore" if "GMV" in m and v >= 1e7 else FMT[m].format(v))
        l, r = st.columns([1, 3]); m = l.radio("Measure", METRICS, index=4)
        dim = l.selectbox("Split by", ["week_no", "hour_band", "city", "experiment_group", "hr"], format_func={"week_no": "Week", "hour_band": "Hour band", "city": "City", "experiment_group": "Experiment group", "hr": "Hour"}.get)
        s = summary(f, dim); r.plotly_chart(bar(s[m].rename(index=WEEK) if dim == "week_no" else s[m], m), width="stretch")
        with st.expander("Table"): st.dataframe(s.style.format(FMT))
        st.caption("Margin = 22% of (GMV - discount) + delivery fee - rider - packaging - night store cost. Each store-night's Rs 2,300 is shared equally by that store-night's orders. Refunds are shown separately. Repeat rate = customers with 2+ orders in the selection.")

with t2:
    st.write("Pick a city, then a store, then an hour. The filters above still apply.")
    x, y, z = st.columns(3); g = f
    c1 = x.selectbox("City", ["All"]+sorted(g.city.unique()), key="dc"); g = g if c1 == "All" else g[g.city == c1]
    s1 = y.selectbox("Store", ["All"]+sorted(g.store_id.unique())) if c1 != "All" else "All"; g = g if s1 == "All" else g[g.store_id == s1]
    h1 = z.selectbox("Hour", ["All"]+sorted(g.hr.unique().tolist())) if s1 != "All" else "All"; g = g if h1 == "All" else g[g.hr == h1]
    lvl = "city" if c1 == "All" else "store_id" if s1 == "All" else "hr"
    if g.empty: st.info("No orders match.")
    else:
        s = summary(g, lvl); st.plotly_chart(bar(s["Margin per order (Rs)"], "Margin per order (Rs)"), width="stretch"); st.dataframe(s.style.format(FMT), width="stretch")
        if s1 != "All":
            st.write(f"Orders ({len(g):,}; latest 500 shown)")
            st.dataframe(g.sort_values("ts_ist", ascending=False).head(500)[["order_id", "ts_ist", "customer_id", "experiment_group", "gmv", "discount", "refund_amount", "on_time", "net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "cm"]], hide_index=True)

with t3:
    st.caption("Uses every assigned user, including those who never ordered. Only the City filter applies here.")
    A = assigned[assigned.city.isin(city)] if city else assigned
    N = df[(df.band == "night") & (df.city.isin(city) if city else True)]; size = A.groupby("experiment_group").size()
    per = N.groupby(["experiment_group", "week_no"], observed=True).size().unstack(0)/size
    lift = 100*(N[N.experiment_group == "free_delivery"].shape[0]/size.free_delivery/(N[N.experiment_group == "control"].shape[0]/size.control)-1)
    cmv = N.assign(v=N.cm+N.night_store_cost).groupby("experiment_group", observed=True).v.sum()/size
    p, q, r = st.columns(3); p.metric("Lift in night orders per user", f"{lift:.2f}%")
    q.metric("Free delivery: margin per user before store cost", f"Rs {cmv.free_delivery:.2f}"); r.metric("Control: margin per user before store cost", f"Rs {cmv.control:.2f}")
    fig = go.Figure([go.Scatter(x=[WEEK[w] for w in per.index], y=per[g], name=GROUP[g], line=dict(color=col, width=2), marker_size=8) for g, col in (("free_delivery", BLUE), ("control", ORANGE))])
    fig.update_layout(title="Night orders per assigned user, by week", height=360, yaxis_rangemode="tozero", hovermode="x unified", margin=dict(l=10, r=10, t=45, b=10)); st.plotly_chart(fig, width="stretch")
    with st.expander("Table"): st.dataframe(per.rename(index=WEEK, columns=GROUP).style.format("{:.4f}"))

with t4:
    st.caption("Matches keywords to a fixed set of measures, splits and filters, then computes the answer from the clean data. It ignores the filters above and defaults to weeks since launch.")
    q = st.text_input("Question", placeholder="Which city has the worst night margin?")
    if q:
        got = parse(q)
        if got is None: st.warning("I can answer about: " + ", ".join(METRICS) + ". Try naming one of these.")
        else:
            m, dim, flt = got; g = df
            for kk, v in flt.items(): g = g[g[kk].isin(v)]
            wks = flt["week_no"]; st.write(f"**Read as:** {m}" + (f", split by {dim}" if dim else "") + "; " + "; ".join([", ".join(map(str, v)) for kk, v in flt.items() if kk != "week_no"] + [f"weeks {wks[0]} to {wks[-1]}"]))
            if g.empty: st.info("No orders match that question.")
            else:
                s = summary(g, dim)[[m]]
                if dim: st.plotly_chart(bar(s[m], m), width="stretch"); st.dataframe(s.style.format(FMT[m]))
                else: st.metric(m, FMT[m].format(s[m].iloc[0]))
