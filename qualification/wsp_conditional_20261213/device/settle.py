"""Rebuild the historical settlement from R16 tick archives. Run with -B."""
from pathlib import Path as P
import json,os,hashlib,sys,base64,gzip,io
import numpy as np
from decimal import Decimal as dec
os.umask(0o077)
assert __debug__
cfg=json.load(sys.stdin)
d=P(cfg['cache']).resolve()
folder=P(cfg['workspace']).resolve()
folder.mkdir(mode=0o700,exist_ok=True)
assert folder!=d and d not in folder.parents
root=d/'merged'
sha=lambda b:hashlib.sha256(b).hexdigest()
def pin(p,h):
 b=p.read_bytes();assert sha(b)==h;return b
a=json.loads(pin(root/'merged.json','8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'))
rec=json.loads(pin(root/'provenance.json','bc6afa38828174958090887ba528467abc5fe3d8d0749fe507de7e96de163f1b'))
provs={x[0]:x[1]=='fresh'for x in rec}
assert all(a['files'][k]['sha']==h for k,_,h in rec)
slots=[s for u in a['days']for s in u['slots']]
ix=np.array([i for i,x in enumerate(slots)if x is not None])
assert len(ix)==935 and len(slots)==1248
# Only previously evaluated historical panels are used.
import bisect
os.chdir(root);sys.path.insert(0,str(root))
for k,h in [('plan.json','0e004c146a8c1dce9ed06e47389658ec6e00ecdf09c40168cf983f32e50feb61'),('public_tick_contract.py','55917dd1a1f158b9ef927d70b0c9f1f9d8d7065eddba0cf01f2307df7ad7a24d'),('extract.py','ad0bf5b6849bf27cbaa842078a614417daf4299d48da87009c0c534cdf9fcba8'),('driver.py','73253662813962cb9244ab5133c25a56fc7c6793dd4c9b73b48d50bbadd57eb3')]:
 pin(P(k),h)
import driver as g
use=range(len(a['days']))
assert len(use)==312
out=[]
for i in use:
 y=a['days'][i];part=y['part'];g.SPANS=[[y['day'],y['start_hour'],y['start_hour']+1,part]]
 t=g.HOURS[i];assert g.key(t)==rec[i][0]
 # Use the same hour. A first-slot anchor can also need preceding ticks.
 hh=g.HOURS
 if i and (hh[i]-hh[i-1]).total_seconds()==3600:g.HOURS=hh[i-1:i+1]
 else:g.HOURS=[t]
 for h in g.HOURS:
  k=g.key(h);pin(root/'ticks'/k,a['files'][k]['sha'])
 view,targets,future=g.build(True);g.HOURS=hh
 assert json.loads(g.pack(view['days'][0]))==y, (i, [k for k in y if json.loads(g.pack(view['days'][0]))[k]!=y[k]])
 p=targets[0];b={}
 for r in future:b[r[0]]=r
 for k,s in enumerate(y['slots']):
  arr=[np.nan]*6;rec0=[-1]*5;why=[0]*3
  if s:
   tmp=b[s['state']['anchor_ms']]
   if len(tmp)>2:rec0=[int(tmp[u])for u in (1,7,15,16,18)]
   for ii,lag in enumerate([1,250,1000]):
    z=p['paths'][lag][k]
    if 'reason'in z:why[ii]=1+['entry_wait','exit_wait','path_gap_or_conflict'].index(z['reason'])
    else:arr[2*ii:2*ii+2]=[z['gross'],z['spread_cost']]
  out.append((arr,rec0,why))
pay=np.array([x[0]for x in out]).reshape(-1,3,2)

part=np.array([v['part']for v in a['days']for s in v['slots']])[ix]
day=np.array([v['day']for v in a['days']for s in v['slots']])[ix]
y=np.array([x[1]for x in out],dtype='i4')[ix]
assert part.tolist()==list('B'*224+'C'*229+'F'*482)
assert sum(y[:224,0]>=0)==200
ag=np.array([s['state']['anchor_ms']for s in slots if s])
raw=np.array([[[int(t),int(dec(b)*100000),int(dec(c)*100000)]for t,b,c in s['state']['quotes']]for s in slots if s])
body=io.BytesIO();np.savez_compressed(body,y=y,ix=ix,anchor=ag,day=day,part=part,pay=pay[ix],raw=raw)
r=body.getvalue()
path=folder/'private.npz'
if not path.exists():
 with path.open('xb')as f:f.write(r)
assert path.read_bytes()==r
print('settled',sha(r),len(r),[(k,int(((part==k)&(y[:,0]>=0)).sum()),int(np.isfinite(pay[ix[part==k]]).all((1,2)).sum()))for k in 'BCF'])
