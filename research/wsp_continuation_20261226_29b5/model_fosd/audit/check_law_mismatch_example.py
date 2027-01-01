"""Exact illustrative law-mismatch counterexample; no model or fresh data."""
from fractions import Fraction as F
from pathlib import Path
import json,hashlib
def pmf(points):
 d={F(x):F(p) for x,p in points}
 assert all(p>=0 for p in d.values()) and sum(d.values(),F())==1
 return d
def cdf(d,x):return sum((p for y,p in d.items() if y<=x),F())
def mean(d):return sum((x*p for x,p in d.items()),F())
def risk(d,alpha=F(1,20)):
 remain=alpha;integral=F()
 for x,p in sorted(d.items()):
  mass=min(remain,p);integral+=mass*(-x);remain-=mass
  if not remain:break
 assert remain==0
 return integral/alpha
def review(parent,candidate):
 thresholds=sorted(set(parent)|set(candidate))
 rows=[{'threshold':str(x),'F_parent_minus_F_candidate':str(cdf(parent,x)-cdf(candidate,x))} for x in thresholds]
 dm=mean(candidate)-mean(parent);dr=risk(candidate)-risk(parent);dn=F(-1)
 return {'all_thresholds':[str(x) for x in thresholds],'cdf_rows':rows,'FOSD':all(F(r['F_parent_minus_F_candidate'])>=0 for r in rows),'delta_mean':str(dm),'delta_risk':str(dr),'delta_task_decisions':str(dn),'delta_J':str(dm-dr/4-dn/100)}
own=review(pmf([('-11/10','2/5'),('9/10','3/5')]),pmf([('-1','2/5'),('1','3/5')]))
independent=review(pmf([('-11/10','1/10'),('9/10','9/10')]),pmf([('-1','3/5'),('1','2/5')]))
assert own['FOSD'] and F(own['delta_mean'])>0 and own['delta_J']=='27/200'
assert not independent['FOSD'] and independent['delta_J']=='-173/200'
out={'schema':'hepta.wsp.exact-own-law-counterexample.v1','passed':True,'own_law':own,'independent_law':independent,
'scope':'Analytic counterexample to transfer from own-law FOSD to a different law. Not checkpoint or fresh-world performance.',
'model_calls':0,'sampled_worlds':0,'model_updates':0,'production_eligible':False}
p=Path(__file__).with_name('LAW_MISMATCH_COUNTEREXAMPLE.public.json');p.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({'passed':True,'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}))
