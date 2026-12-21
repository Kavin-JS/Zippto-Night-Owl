"""Experiment readout. Run from the CSV folder after analysis.sql logic (executes it first)."""
import re, sys, pathlib, duckdb, numpy as np, pandas as pd
c = duckdb.connect()
sql = pathlib.Path(__file__).with_name('analysis.sql').read_text()
for s in c.extract_statements(re.sub(r'(?m)^\.print.*$', '', sql)):
    c.execute(s)
a = pd.read_csv('experiment_assignment.csv')
e = c.execute('SELECT *, net_rev-rider-pack-refund AS cm FROM econ').df()
pre = c.execute('SELECT customer_id, count(*) n FROM orders WHERE NOT since_launch GROUP BY 1').df()
u = a.set_index('customer_id')
night, day = e[e.band=='night'], e[e.band=='day']
u['pre_orders'] = pre.set_index('customer_id').n
u['night_orders'] = night.groupby('customer_id').size()
u['converted'] = (u.night_orders>0).astype(float)
u['day_orders'] = day.groupby('customer_id').size()
u['cm_all'] = e.groupby('customer_id').cm.sum()
u['cm_night'] = night.groupby('customer_id').cm.sum()
u = u.fillna({k:0 for k in ['pre_orders','night_orders','converted','day_orders','cm_all','cm_night']})

def compare(t, z):
    diff = t.mean()-z.mean(); se = np.sqrt(t.var()/len(t)+z.var()/len(z))
    return dict(control=z.mean(), free=t.mean(), diff=diff, lo=diff-1.96*se, hi=diff+1.96*se, z=diff/se)

g = u.experiment_group
rows = {m: compare(u[m][g=='free_delivery'], u[m][g=='control'])
        for m in ['pre_orders','night_orders','converted','day_orders','cm_night','cm_all']}
aov = night.merge(a, on='customer_id')
# AOV interval treats orders as independent, so it is slightly narrow
rows['night_aov'] = compare(aov.gmv[aov.experiment_group=='free_delivery'], aov.gmv[aov.experiment_group=='control'])
print(pd.DataFrame(rows).T.round(4).to_string())
print('\nUsers per group:', g.value_counts().to_dict())

night = night.merge(a, on='customer_id')
night['week'] = (night.ts - pd.Timestamp('2026-09-28')).dt.days//7 + 1
w = night.groupby(['week','experiment_group']).size().unstack()/g.value_counts()
w['lift_pct'] = 100*(w.free_delivery/w.control-1)
print('\nNight orders per user by week\n', w.round(4).to_string())
