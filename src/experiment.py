"""Experiment readout, scenarios, bonus analyses. Run after build.py: python src/experiment.py"""
import os, json, numpy as np, pandas as pd, duckdb
from scipy import stats
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
con = duckdb.connect("data/processed/zippto.duckdb"); con.execute(open("sql/03_experiment.sql").read())
u = con.execute("select * from exp_users order by customer_id").df()
F, C = u[u.grp=="free_delivery"], u[u.grp=="control"]; R = {}
def show(t, d): print(f"\n## {t}"); print(d.to_string(index=False) if isinstance(d, pd.DataFrame) else d)

# 1. Randomisation checks
R["srm_p"] = stats.chisquare([len(F), len(C)]).pvalue
R["city_p"] = stats.chi2_contingency(pd.crosstab(u.grp, u.city))[1]
R["pre_orders_p"] = stats.ttest_ind(F.pre_orders, C.pre_orders, equal_var=False).pvalue
R["pre_gmv_p"] = stats.ttest_ind(F.pre_gmv, C.pre_gmv, equal_var=False).pvalue
R["pre_active_p"] = stats.chi2_contingency(pd.crosstab(u.grp, u.pre_orders>0), correction=False)[1]
R["tenure_p"] = stats.ttest_ind(*(pd.to_datetime(d.signup_date).astype("int64")/8.64e13 for d in (F, C)), equal_var=False).pvalue
R.update(n_free=len(F), n_control=len(C), pre_orders_free=F.pre_orders.mean(), pre_orders_control=C.pre_orders.mean(),
         pre_active_free=(F.pre_orders>0).mean(), pre_active_control=(C.pre_orders>0).mean())

# 2. Effects per assigned user: Welch test, delta-method CI for relative lift
def eff(f, c):
    f, c = np.asarray(f, float), np.asarray(c, float); mf, mc = f.mean(), c.mean()
    vf, vc = f.var(ddof=1)/len(f), c.var(ddof=1)/len(c); d = mf-mc; se = (vf+vc)**.5
    r = mf/mc; ser = (vf/mc**2 + mf**2*vc/mc**4)**.5
    return dict(free=mf, control=mc, diff=d, lo=d-1.96*se, hi=d+1.96*se, lift_pct=100*(r-1), lift_lo=100*(r-1-1.96*ser),
                lift_hi=100*(r-1+1.96*ser), p=stats.ttest_ind(f, c, equal_var=False).pvalue)
def ratio(num, den):   # per-order metric, clustered by user
    out = []
    for d in (F, C):
        n, m = d[num].to_numpy(float), d[den].to_numpy(float); r = n.sum()/m.sum()
        out.append((r, ((n-r*m).var(ddof=1)/len(d))**.5/m.mean()))
    (rf, sf), (rc, sc) = out; d, se = rf-rc, (sf**2+sc**2)**.5; ser = ((sf/rc)**2+(rf*sc/rc**2)**2)**.5
    return dict(free=rf, control=rc, diff=d, lo=d-1.96*se, hi=d+1.96*se, lift_pct=100*(rf/rc-1), lift_lo=100*(rf/rc-1-1.96*ser),
                lift_hi=100*(rf/rc-1+1.96*ser), p=2*stats.norm.sf(abs(d/se)))
E = [dict(metric="Night conversion (any night order)", **eff(F.night_orders>0, C.night_orders>0)),
     dict(metric="Night orders per assigned user", **eff(F.night_orders, C.night_orders)),
     dict(metric="Night orders per night customer*", **eff(F.night_orders[F.night_orders>0], C.night_orders[C.night_orders>0])),
     dict(metric="Night AOV (Rs)*", **ratio("night_gmv", "night_orders")),
     dict(metric="Night margin per order before store cost (Rs)*", **ratio("night_cm", "night_orders")),
     dict(metric="Night margin per assigned user before store cost (Rs)", **eff(F.night_cm, C.night_cm)),
     dict(metric="Day orders per assigned user", **eff(F.day_orders, C.day_orders)),
     dict(metric="Total margin per assigned user, day + night (Rs)", **eff(F.total_cm, C.total_cm))]
E = pd.DataFrame(E); E.to_csv("outputs/experiment_effects.csv", index=False); show("Effects", E.round(4))
# CUPED-style adjustment on pre-period orders, plus activity flag, tenure and city
X = np.column_stack([np.ones(len(u)), u.grp=="free_delivery", u.pre_orders, u.pre_orders>0, pd.to_datetime(u.signup_date).astype("int64")/1e18, pd.get_dummies(u.city, drop_first=True)]).astype(float)
for y in ("night_orders", "night_cm"):
    XtX = np.linalg.inv(X.T@X); b = XtX@X.T@u[y]; e = (u[y]-X@b).to_numpy(); V = XtX@(X.T*e**2)@X@XtX
    R[f"adj_{y}"], R[f"adj_{y}_se"] = b[1], V[1,1]**.5
# Bootstrap over users, as a check on the formula CIs
rng = np.random.default_rng(7); B = 4000; bl = []; bm = []
for _ in range(B):
    i, j = rng.integers(0, len(F), len(F)), rng.integers(0, len(C), len(C))
    bl.append(F.night_orders.to_numpy()[i].mean()/C.night_orders.to_numpy()[j].mean()-1); bm.append(F.night_cm.to_numpy()[i].mean()-C.night_cm.to_numpy()[j].mean())
R["boot_lift"] = list(100*np.percentile(bl, [2.5, 97.5])); R["boot_cm"] = list(np.percentile(bm, [2.5, 97.5]))
R["mde_pct"] = 100*2.8*(F.night_orders.var()/len(F)+C.night_orders.var()/len(C))**.5/C.night_orders.mean()

# 3. Novelty: weekly effect and a trend test on the per-user weekly slope
W = [f"w{i}" for i in range(1, 9)]
wk = pd.DataFrame([dict(week=i+1, **eff(F[w], C[w])) for i, w in enumerate(W)]); wk.to_csv("outputs/experiment_weekly.csv", index=False); show("Weekly", wk.round(4))
score = lambda d: d[W].to_numpy(float)@(np.arange(1, 9)-4.5)/42
s = eff(score(F), score(C)); R["trend_diff_per_week"], R["trend_lo"], R["trend_hi"], R["trend_p"] = s["diff"], s["lo"], s["hi"], s["p"]
for n, a in (("first4", W[:4]), ("last4", W[4:]), ("last2", W[6:])):
    R[n] = eff(F[a].sum(axis=1), C[a].sum(axis=1))
# margin effect in the last 2 weeks
l2 = con.execute("""select a.experiment_group grp, coalesce(sum(o.cm_before_store),0) cm from assignment a left join orders_clean o
  on o.customer_id=a.customer_id and o.band='night' and o.week_no>=15 group by a.customer_id, a.experiment_group""").df()
R["last2_cm"] = eff(l2.cm[l2.grp=="free_delivery"], l2.cm[l2.grp=="control"])

# 4. City scenarios: charge everyone, using the randomised control group as the forecast of paid behaviour
sc = con.execute("""with e as (select city, grp, count(*) users, sum(night_orders) n, sum(night_cm) cm from exp_users group by all),
 s as (select city, sum(store_cost) store, count(*) sn from store_nights group by 1)
 select city, sum(n)::int orders_now, sum(cm)-any_value(store) cm_now,
   sum(users)*max(n/users) filter(grp='control') orders_charged,
   sum(users)*max(cm/users) filter(grp='control') cm_charged_before_store, any_value(store) store, any_value(sn) store_nights
 from e join s using(city) group by city order by city""").df()
sc["cm_charged"] = sc.cm_charged_before_store-sc.store
sc["cm_charged_per_order"] = sc.cm_charged/sc.orders_charged
sc["orders_per_store_night_charged"] = sc.orders_charged/sc.store_nights
sc["breakeven_orders_per_store_night"] = 2300/(sc.cm_charged_before_store/sc.orders_charged)
sc["cm_two_stores_full_demand"] = sc.cm_charged_before_store-sc.store/2
sc["demand_retention_needed_two_stores"] = sc.store/2/sc.cm_charged_before_store
sc.to_csv("outputs/city_scenarios.csv", index=False); show("City scenarios", sc.round(2).T.reset_index())
# bootstrap uncertainty for the charged scenario, by city
ci = {}
for city, g in u.groupby("city"):
    x = g.night_cm[g.grp=="control"].to_numpy(); m = len(g); st = sc.store[sc.city==city].iloc[0]; se = x.std(ddof=1)/len(x)**.5
    ci[city] = [m*(x.mean()-1.96*se)-st, m*(x.mean()+1.96*se)-st]
R["charged_ci"] = ci

# 5. Refund sensitivity
R["refund_per_night_order"] = con.execute("select sum(refund_amount)/count(*) from orders_clean where band='night'").fetchone()[0]
R["night_total_cm"] = float(sc.cm_now.sum())

# 6. Habit evidence
coh = con.execute("""with f as (select customer_id, min(week_no) w0 from orders_clean where band='night' group by 1)
 select w0-8 first_week, week_no-w0 weeks_after, count(distinct customer_id) active from orders_clean join f using(customer_id)
 where band='night' group by all order by all""").df()
coh["pct"] = 100*coh.active/coh.groupby("first_week").active.transform("first"); coh.to_csv("outputs/night_cohorts.csv", index=False)
show("Cohorts %", coh.pivot(index="first_week", columns="weeks_after", values="pct").round(1).reset_index())

# 7. Bonus: do night users order more by day?
d = u[u.pre_orders>0]; nu, nn = d[d.night_orders>0], d[d.night_orders==0]
R["did_day_all"] = eff(nu.day_orders-nu.pre_orders, nn.day_orders-nn.pre_orders)
R["day_pre_night_users"], R["day_post_night_users"], R["day_pre_others"], R["day_post_others"] = nu.pre_orders.mean(), nu.day_orders.mean(), nn.pre_orders.mean(), nn.day_orders.mean()

# 8. Bonus: 4-week night forecast. Backtest simple methods on the last 14 nights, then project.
n = con.execute("select night_date d, sum(night_orders)::int n from store_nights group by 1 order by 1").df()
y = n.n.to_numpy(float); t = np.arange(len(y)); tr, te = y[:42], y[42:]
p1 = np.polyfit(t[:42], tr, 1); preds = {"Mean of last 14 nights": np.full(14, tr[-14:].mean()), "Linear trend": np.polyval(p1, t[42:]), "Same weekday last week": np.tile(tr[-7:], 2)}
bt = pd.DataFrame([dict(method=k, mape_pct=100*np.mean(abs(v-te)/te), bias=np.mean(v-te)) for k, v in preds.items()]); bt.to_csv("outputs/forecast_backtest.csv", index=False); show("Backtest", bt.round(2))
base = y[-14:].mean(); sd = y[-14:].std(ddof=1); paid = float(C[W].sum().sum()/len(C)*len(u)/56)
fc = pd.DataFrame([dict(week=i, as_is=7*base, lo=7*base-1.96*sd*(7+49/14)**.5, hi=7*base+1.96*sd*(7+49/14)**.5, waiver_ended=7*paid) for i in range(1, 5)])
fc.to_csv("outputs/forecast.csv", index=False); show("Forecast", fc.round(0))
# 9. Unit economics by hour band and city (since launch); night store cost spread over all store-nights
ue = con.execute("""with o as (select case when hr<4 then '00-04 night' when hr<12 then '06-12' when hr<17 then '12-17' when hr<22 then '17-22' else '22-24' end hour_band,
  coalesce(city,'All cities') city, count(*) orders, avg(gmv) gmv, avg(discount) discount, avg(net_revenue) net_revenue, avg(rider_cost) rider, avg(packaging_cost) packaging, avg(cm_before_store) cm_before_store
  from (select * from orders_clean where since_launch) group by hour_band, rollup(city)),
 s as (select coalesce(city,'All cities') city, sum(store_cost) store from store_nights group by rollup(city))
 select hour_band, o.city, orders, gmv, discount, net_revenue, rider, packaging,
   case when hour_band='00-04 night' then store/orders else 0 end night_store,
   cm_before_store - case when hour_band='00-04 night' then store/orders else 0 end cm_per_order
 from o join s on s.city=o.city order by hour_band, o.city""").df()
ue.to_csv("outputs/unit_economics.csv", index=False); show("Unit economics", ue.round(2))
R["naive"] = dict(night_orders_before_launch_if_utc_ignored=con.execute("""select count(*) from orders_dedup where status='DELIVERED' and not is_test
  and hour(cast(replace(replace(created_at_raw,'T',' '),'Z','') as timestamp))<4 and cast(replace(replace(created_at_raw,'T',' '),'Z','') as timestamp)<'2026-09-28'""").fetchone()[0],
  night_refund_rate_pct_if_refund_row_time_used=con.execute("""select 100*sum(refund_amount)/(select sum(gmv) from orders_clean where band='night') from refunds where hour(refund_row_ts)<4 and refund_row_ts>='2026-09-28'""").fetchone()[0])
json.dump(R, open("outputs/experiment_stats.json", "w"), indent=1, default=float); print(json.dumps(R, indent=1, default=float)); con.close()
