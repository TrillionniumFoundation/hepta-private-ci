import numpy as np,datetime as dt,json,hashlib
from pathlib import Path as P
z=np.load("evidence/sample.npz")
ex=set().union(*(set(z[k+'_t']//3600000)for k in 'TAYXWZ'))
sch=[]
for i in range(37):
 d=dt.datetime(2026,11,5,tzinfo=dt.timezone.utc)+dt.timedelta(days=i)
 if d.weekday()>4:continue
 for h in range(22 if d.weekday()==4 else 24):
  n=int(d.timestamp()//3600)+h
  if n in ex:continue
  k='B'if n*3600000<z['T_t'].min() else ('F'if n*3600000>z['T_t'].max() else 'C')
  sch.append([str(d.date()),h,h+1,k])
s=json.dumps(sch);P('r16/device/plan.json').write_text(s)
print(hashlib.sha256(s.encode()).hexdigest(),[(k,sum(d[-1]==k for d in sch))for k in 'BCF'])
