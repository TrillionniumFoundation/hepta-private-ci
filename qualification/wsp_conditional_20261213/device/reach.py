"""Upper envelope of the historical v8 readout under unlimited scorer interventions.
All oracles may inspect settlements. Do not deploy. No model tensors required.
"""
from pathlib import Path
import json,sys,hashlib,io
import numpy as np
cfg=json.load(sys.stdin)
root=Path(cfg['workspace']);buf=(root/'private.npz').read_bytes()
assert __debug__ and hashlib.sha256(buf).hexdigest()==cfg['settled']
a=np.load(io.BytesIO(buf));sel=a['part']=='F';ix=a['ix'][sel];dates=a['day'][sel];pay=a['pay'][sel];raw=a['raw'][sel].astype(float)
beta=np.array([.014353127778658879,.15211857960919384,.22548745152495278,.25316896161095026,.14768071338654457,.1212334209066301,.04620669842602081])
alpha=.0397510467570488;assert abs(alpha+sum(beta)-1)<1.e-12
M=np.array([-13,-6,-2,0,2,6,13]);G=15/16
V=G*np.array([[0,.013350944279869194,.014747962023200866],[0,.00991943882109121,.010485844488565524],[0,.005577979462883188,.005577979462883188],[0,0,0]])
c=2.e4*(raw[:,-1,2]-raw[:,-1,1])/(raw[:,-1,2]+raw[:,-1,1])
A=np.stack([np.clip(side*M-c[:,None,None]-.1+V[ix%4,:2,None],-4,4)-V[ix%4,1:,None] for side in [1,-1]],2)
E=A@(beta/(1-alpha))
mx=A.max(-1);mn=A.min(-1)
U=(1-alpha)*E+alpha*mx;L=(1-alpha)*E+alpha*mn
assert U[:,:,0].max()<0
# With a negative Call advantage, Put is admissible iff U>0. Waiting is
# admissible iff L<=0 under argmax with wait first. Endpoints are in closed simplex.
def summarize(x):return [int((x[:,i]).sum())for i in (0,1)]
unpriced=~np.isfinite(pay).all((1,2))
threshold=np.where(E[:,:,0]>=0,0.,-E[:,:,0]/(mx[:,:,0]-E[:,:,0]))
for side in (0,1):assert (mx[:,:,side]==A[:,:,side,(6,0)[side]]).all()
out=dict(inputs=len(ix),missing=int(unpriced.sum()),call_max=float(U[:,:,0].max()),put_max=float(U[:,:,1].max()),
         forced=summarize(L[:,:,1]>0),impossible=summarize(U[:,:,1]<=0),flexible=summarize((L[:,:,1]<=0)&(U[:,:,1]>0)),
         forced_unpriced=summarize((L[:,:,1]>0)&unpriced[:,None]),alpha=alpha,
         critical_mix=np.quantile(threshold,[0,.1,.5,.9,1],axis=0).tolist())
# Lags may have different missingness. Require complete quotes at all 3 lags.
# Optimize each lane and hour independently. Its max is an upper bound for
# any policy required to survive every lane. Values at unattainable states are -inf.
def ceiling(force=True,both=False):
 sizes=len(np.unique(ix//4))
 avail=np.zeros((1248,2,3),bool);avail[:,:,0]=True
 if force:avail[ix,:,0]=L[:,:,1]<=0
 avail[ix,:,1]=(~unpriced[:,None])&((U[:,:,1]>0) if force else True)
 if both:avail[ix,:,2]=~unpriced[:,None]
 # 3 execution lags and an adversarial per-trade lag.
 g=np.stack([s*pay[:,:,0]-pay[:,:,1]-.50 for s in (-1,1)],1)
 g=np.concatenate([g,np.min(g,-1,keepdims=True)],-1)
 gain=np.zeros((1248,3,4));gain[ix,1:]=np.nan_to_num(g)
 hours,first=np.unique(ix//4,return_index=True)
 day=dates[first]
 result={}
 for tag in ('cash','utility','minimum_gaps'):
  value=np.zeros((312,3,4))
  for t in range(3,-1,-1):
   v=gain[t::4];ok=avail[t::4].copy()
   if tag=='minimum_gaps':
    now=ix%4==t;miss=np.zeros(312,dtype=bool);miss[ix[now]//4]=unpriced[now]
    v=np.zeros_like(v);v[miss,1:]=-1
    ok[ix[now]//4,:,1]=U[now,:,1]>0 if force else True
    if both:ok[ix[now]//4,:,2]=True
   end=np.stack([value[:,1:],value[:,:2],value[:,:2]],axis=2)
   new=v[:,None]+(G if tag=='utility'else 1)*end
   if tag=='utility':new=np.where(np.isfinite(end),new.clip(-4,4),-np.inf)
   value[:,1:]=np.where(ok[:,:,:,None],new,-np.inf).max(2)
  u=value[hours,2];count=int((~np.isfinite(u[:,0])).sum())
  if tag=='minimum_gaps':result[tag]=int(-u[:,0].sum());continue
  if count:result[tag]=dict(infeasible_hours=count);continue
  byday=np.array([u[day==d].sum(0)for d in np.unique(day)])
  delete=byday.sum(0)-np.sort(byday.clip(min=0),axis=0)[-2:].sum(0)
  result[tag]=dict(optimum=u.sum(0).tolist(),delete=delete.tolist())
 return result
out.update(v8=ceiling(),put_wait=ceiling(False),unrestricted=ceiling(False,True))
print(json.dumps(out,allow_nan=False))
