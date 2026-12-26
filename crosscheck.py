"""Independent pandas recomputation of all 12 answers (does not reuse analysis.sql)."""
import json, pandas as pd, numpy as np
o = pd.read_csv('orders.csv')
o['utc'] = o.created_at.str.endswith('Z')
t = pd.to_datetime(o.created_at.str.replace('T', ' ').str.rstrip('Z'))
o['ts'] = t + pd.to_timedelta(np.where(o.utc, 330, 0), unit='m')
cm = {'bombay':'Mumbai','mumbai':'Mumbai','bangalore':'Bengaluru','blr':'Bengaluru','bengaluru':'Bengaluru',
      'gurgaon':'Gurugram','gurugram':'Gurugram','hyd':'Hyderabad','hyderabad':'Hyderabad'}
o['city'] = o.city.str.strip().str.lower().map(cm)
n0, n_utc = len(o), int(o.utc.sum())
o = o.drop_duplicates(['order_id','status'])
print('Q10 dups removed', n0-len(o), '| Q11 UTC rows', n_utc)
o = o[~o.is_test]
o['parent'] = o.order_id.str.replace(r'-R$', '', regex=True)
ref = o[o.status=='REFUNDED'].groupby('parent').gmv.sum().abs()
d = o[o.status=='DELIVERED'].copy()
d['refund'] = d.order_id.map(ref).fillna(0)
print('Q1 delivered', len(d))
d = d[d.ts >= '2026-09-28'].copy()
d['night'] = d.ts.dt.hour < 4
print('Q2 net GMV', (d.groupby('city').gmv.sum()-d.groupby('city').refund.sum()).round(2).sort_values(ascending=False).to_dict())
print('Q3 night share %', round(100*d.night.mean(), 2))
print('Q4 AOV', d.groupby('night').gmv.mean().round(2).to_dict())
print('Q5 on-time %', (100*(d.delivered_minutes<=d.promised_minutes).groupby(d.night).mean()).round(2).to_dict())
print('Q9 refund %', (100*d.groupby('night').refund.sum()/d.groupby('night').gmv.sum()).round(2).to_dict())
nc = d[d.night].groupby('customer_id').size()
print('Q8 repeat %', round(100*(nc>=2).mean(), 2))
k = json.load(open('cost_sheet.json'))
print('cost keys:', k)

rider = pd.read_csv('cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
d['cm'] = (k['gross_margin_on_goods']*(d.gmv-d.discount) + d.delivery_fee
           - d.ts.dt.hour.map(rider) - k['packaging_cost_per_order'])
st = pd.read_csv('stores.csv')
nights = (d.ts.max().normalize() - pd.Timestamp('2026-09-28')).days + 1
store_cost = st[st.night_enabled].groupby('city').size() * nights * k['night_store_cost_per_store_per_night_inr']
n, day = d[d.night], d[~d.night]
print('Q6 margin/order night', round((n.cm.sum()-store_cost.sum())/len(n), 2), 'day', round(day.cm.mean(), 2))
g = n.groupby('city')
print('Q7 night margin/order by city', ((g.cm.sum()-store_cost)/g.size()).round(2).sort_values().to_dict())
a = pd.read_csv('experiment_assignment.csv').set_index('customer_id').experiment_group
per_user = nc.reindex(a.index, fill_value=0).groupby(a).mean()
print('Q12 night orders/user', per_user.round(3).to_dict(),
      'lift %', round(100*(per_user.free_delivery/per_user.control-1), 2))
