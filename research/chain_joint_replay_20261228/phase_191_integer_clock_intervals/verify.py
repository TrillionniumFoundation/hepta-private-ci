"""Finite clock feasibility only. Integer nanoseconds. Controller timing is not used for fitting."""
import json,hashlib
from pathlib import Path
from fractions import Fraction as F
root=Path(__file__).resolve().parent
hosts=['desktop','rog','ai395','x230']
def need(v,s):
 if not v:raise ValueError(s)
def assess(samples):
 # observations (lo_x, hi_x, lo_y, hi_y) in chronological order
 # all i,j need lo_y[j] - r*hi_x[j] <= hi_y[i] - r*lo_x[i] + 2 epsilon
 need(all(a<=b and c<=d for a,b,c,d in samples),'order')
 need(all(i[1]<j[0] for i,j in zip(samples,samples[1:])),'disjoint')
 lo=F(0);hi=None;li=ui=None
 for j,(a,b,c,d) in enumerate(samples):
  for i,(e,f,g,h)in enumerate(samples[:j]):
   x=F(c-h,b-e);y=F(d-g,a-f)
   if x>lo:lo=x;li=(i,j)
   if hi is None or y<hi:hi=y;ui=(i,j)
 def fit(r):
  lower=max(c-r*b for a,b,c,d in samples)
  upper=min(d-r*a for a,b,c,d in samples)
  return max(0,(lower-upper+1)//2),lower,upper
 err,l,u=fit(1)
 a,b,c,d=samples[0];e,f,g,h=samples[-1]
 left=F(g-d,f-a);right=F(h-c,e-b)
 def ppm(r):return float((r-1)*10**6)
 result=dict(unit_extra_ns=err,endpoints_ppm=[ppm(left),ppm(right)],affine_feasible=lo<=hi,
            witnesses=[li,ui],extremes_ppm=[ppm(lo),ppm(hi)])
 if lo<=hi and hi>0:
  r=(lo+hi)/2
  _,l,u=fit(r)
  need(l<=u,'witness')
  result['slope']=str(r)
  result['intercept']=str((l+u)/2)
 else:
  i,j=li;k,z=ui
  # These two active inequalities remain contradictory until this much vertical padding at least.
  a=samples[j][1]-samples[i][0];b=samples[z][0]-samples[k][1]
  lower=(lo-hi)*a*b/(2*(a+b))
  need(lower>0,'bound')
  result['necessary_vertical_padding_ns_at_least']= -(-lower.numerator//lower.denominator)
 return result
def validate(sources):
 ans={}
 for host,items in sources.items():
  need(len({v['job_id']for v in items})==len(items),'jobs')
  rows=[]
  for entry in items:
   data=entry['data'];pts=data['points']
   need(data['ns']==[1,1,1] and len(pts)==64,'burst')
   need(all(len(p)==5 and all(type(k)is int for k in p) for p in pts),'types')
   rows.extend(pts)
  res={}
  for name,ix in [('wall_by_mono',(1,3,2,2)),('wall_by_raw',(0,4,2,2)),('mono_by_raw',(0,4,1,3))]:
   res[name]=assess([tuple(p[i]for i in ix) for p in rows])
  ans[host]=dict(samples=len(rows),wall_ns=rows[-1][2]-rows[0][2],fits=res,
       max_read_bracket_ns=max(p[3]-p[1]for p in rows),utc_reference=False,repeated_wall=sum(b[2]==a[2]for a,b in zip(rows,rows[1:])))
 return ans
def report():
 data={k:[json.loads((root/(k+'-'+s+'.json')).read_bytes()) for s in 'abc'] for k in hosts}
 return dict(results=validate(data),domains_independently_attested=0,production_bound=False)
if __name__=='__main__':print(json.dumps(report(),sort_keys=True,indent=2))
