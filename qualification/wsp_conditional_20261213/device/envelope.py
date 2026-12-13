"""Aggregate F-day losses for all complete portfolios and upper benchmark for dynamic switching."""
"""Diagnostics on local-only replicas. Outputs contain aggregate statistics."""
from pathlib import Path
import sys,hashlib,json,zlib,base64,itertools,io
import numpy as np
cfg=json.load(sys.stdin)
directory=Path(cfg['workspace'])
sha=lambda b:hashlib.sha256(b).hexdigest()
b=(directory/'private.npz').read_bytes()
assert __debug__ and sha(b)==cfg['settled']
market=np.load(io.BytesIO(b))

ix=market['ix'];part=market['part'];mask=part=='F'
sel=ix[mask];assert len(sel)==482
dates=market['day'][mask];days=np.unique(dates)
names=[];zz=[];seen=set()
for k,f in enumerate(['experiments','refine','timing']):
 with np.load(directory/(f+'.npz')) as bank:
  for w,z,arm in zip(bank['weights'],bank['z'],bank['names'],strict=True):
   digest=sha(w.tobytes())
   if digest in seen:continue
   seen.add(digest);names.append(str(k)+'_'+str(arm));zz.append(z[mask].astype(float))
assert len(names)==83
z=np.stack(zz);P=np.exp(z-z.max(2,keepdims=True));P/=P.sum(2,keepdims=True)
alpha=.0397510467570488
beta=np.array([.014353127778658879,.15211857960919384,.22548745152495278,.25316896161095026,.14768071338654457,.1212334209066301,.04620669842602081])
M=np.array([-13,-6,-2,0,2,6,13]);G=15/16
V=G*np.array([[0,.013350944279869194,.014747962023200866],[0,.00991943882109121,.010485844488565524],[0,.005577979462883188,.005577979462883188],[0,0,0]])
raw=market['raw'][mask].astype(float);c=2.e4*(raw[:,-1,2]-raw[:,-1,1])/(raw[:,-1,2]+raw[:,-1,1])
A=np.stack([np.clip(side*M-c[:,None,None]-.1+V[sel%4,:2,None],-4,4)-V[sel%4,1:,None] for side in [1,-1]],2)
pay=market['pay'][mask];complete=np.isfinite(pay).all((1,2))
def daily(q):return np.stack([q[dates==d].sum(0) for d in days])
allowed=np.zeros((len(sel),2,2),bool);tracks={};m=0;unpriced=0;nonzero=0
for tag,prob in [('raw',P),('v8',beta+alpha*P),('sym10',.9*(beta+beta[::-1])/(2*(1-alpha))+.1*P),('sym25',.75*(beta+beta[::-1])/(2*(1-alpha))+.25*P)]:
 adv=np.einsum('irak,nik->nira',A,prob)
 policy=np.array([0,1,-1])[np.concatenate([np.zeros(adv.shape[:3]+(1,)),adv],-1).argmax(-1)]
 for l,side in enumerate([1,-1]):allowed[:,:,l]|=(policy==side).any(0)
 for name,pi in zip(names,policy):
  m+=1
  ans=np.zeros(len(sel),int);left=0
  for i,slot in enumerate(sel):
   if i==0 or sel[i-1]//4!=slot//4:left=2
   if left:ans[i]=pi[i,left-1];left-=abs(ans[i])
  if np.any((ans!=0)&~complete):unpriced+=1;continue
  nonzero+=int(np.any(ans))
  key=sha(ans.astype('i1').tobytes())
  if key in tracks:tracks[key]['instances']+=1;continue
  item=dict(example=tag+'_'+name,instances=1,calls=int((ans==1).sum()),puts=int((ans==-1).sum()),daily={})
  for fee in [0,.50]:
   cash=np.where(ans[:,None]!=0,ans[:,None]*pay[:,:,0]-pay[:,:,1]-fee,0)
   U=np.zeros((1248,3));U[sel]=cash
   for j in range(2,-1,-1):U[j::4]=np.clip(U[j::4]+G*np.clip(U[j+1::4],-4,4),-4,4)
   hours=np.unique(sel//4,return_index=True)
   day_u=np.zeros_like(cash);day_u[hours[1]]=U[hours[0]*4]
   item['daily'][str(fee)]=[daily(cash).T.tolist(),daily(day_u).T.tolist()]
  tracks[key]=item
# Hindsight policy over the union. At a state take the sign that maximizes the
# worst immediate cash among the three lags, or wait. Skip every missing quote.
# With equal per-trade fee, the selected support can be tested at other fees too.
def witness(possible):
 reward=np.stack([np.min(s*pay[:,:,0]-pay[:,:,1]-.50,1) for s in [1,-1]],-1)
 r=np.where(possible&complete[:,None,None],reward[:,None,:],-np.inf)
 val=np.zeros((1248,3));choice=np.zeros_like(val,int);inc=np.full((1248,2,2),-np.inf);inc[sel]=r
 for k in range(3,-1,-1):
  end=np.zeros((312,3)) if k==3 else val[k+1::4]*G
  a0=np.concatenate([end[:,1:,None],np.clip(inc[k::4]+end[:,:2,None],-4,4)],axis=2)
  val[k::4,1:]=a0.max(2);choice[k::4,1:]=np.array([0,1,-1])[a0.argmax(2)]
 ans=np.zeros(1248,int);left=np.full(312,2)
 for k in range(4):
  ans[k::4]=choice[k::4][np.arange(312),left];left-=abs(ans[k::4])
 b=ans[sel]
 assert np.all(complete[b!=0])
 cash=np.where(b[:,None]!=0,b[:,None]*pay[:,:,0]-pay[:,:,1]-.5,0)
 paid=np.zeros(1248);paid[sel]=cash.min(1);lo=np.clip(paid,-4,4)
 for k in range(2,-1,-1):lo[k::4]=np.clip(paid[k::4]+G*lo[k+1::4],-4,4)
 assert np.allclose(lo[::4],val[::4,2])
 hours,first=np.unique(sel//4,return_index=True)
 u=np.zeros(len(sel));u[first]=val[4*hours,2]
 def worst(v):return round(float(v.sum()-np.sort(np.maximum(v,0))[-2:].sum()),9)
 return dict(call=int((b==1).sum()),put=int((b==-1).sum()),nominal=float(u.sum()),delete_cash=worst(daily(cash.min(1))),delete_utility=worst(daily(u)))
out=dict(total=m,missing=unpriced,live_paths=nonzero,unique=len(tracks),paths=list(tracks.values()),union=witness(allowed),unrestricted=witness(np.ones_like(allowed)))
data=json.dumps(out,separators=(',',':'),allow_nan=False).encode()
print('BUNDLE',sha(data),base64.b64encode(zlib.compress(data,9)).decode())
