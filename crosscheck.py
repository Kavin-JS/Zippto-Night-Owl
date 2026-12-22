"""Independent pandas recomputation of the key answers (does not reuse analysis.sql)."""
import json, pandas as pd, numpy as np
o = pd.read_csv('orders.csv')
o['utc'] = o.created_at.str.endswith('Z')
t = pd.to_datetime(o.created_at.str.replace('T', ' ').str.rstrip('Z'))
o['ts'] = t + pd.to_timedelta(np.where(o.utc, 330, 0), unit='m')
cm = {'bombay':'Mumbai','mumbai':'Mumbai','bangalore':'Bengaluru','blr':'Bengaluru','bengaluru':'Bengaluru',
      'gurgaon':'Gurugram','gurugram':'Gurugram','hyd':'Hyderabad','hyderabad':'Hyderabad'}
o['city'] = o.city.str.strip().str.lower().map(cm)
n0 = len(o)
o = o.drop_duplicates(['order_id','status'])
print('Q10 dups removed', n0-len(o), '| Q11 UTC rows', int(o.utc.sum()+ (n0-len(o)) - 0) if False else int(pd.read_csv('orders.csv').created_at.str.endswith('Z').sum()))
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
