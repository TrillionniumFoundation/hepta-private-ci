"""Build causal feature views only. No outcome file is allowed as a dependency."""
from pathlib import Path as P
import numpy as np,hashlib,json,sys,os
from scipy.special import gammaincc
D=P(__file__).resolve().parent
def read(p,h):
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h
 return np.load(p)
p=read(D/'inputs.npz','9574c7a2c5bb5fa691196e09184f1b4d80b6f05f251b6d9c6871c83d3e7f47ce')
clock=json.loads(str(p['order']))
t=np.concatenate([np.datetime64(dt,'ms').astype(int)+h*3600000+np.arange(4)*900000+450000 for dt,h,k in clock])
assert len(t)==1248 and len(np.unique(t))==1248
ix=p['ix'];age=t[ix]-p['anchor']
assert np.max(age)<=5000 and np.min(age)>=0 and np.all(np.diff(ix)>0)
raw=np.concatenate([p['first'][:,None,:],p['delta']],axis=1).cumsum(1)
assert raw.shape==(935,24,3) and np.all(raw[:,-1,0]==0)and np.all(raw[:,:,2]>=raw[:,:,1])
mid=raw[:,:,1]+raw[:,:,2];unit=mid[:,-1]
spread=2.e4*(raw[:,-1,2]-raw[:,-1,1])/unit
dt=np.diff(raw[:,:,0],axis=1)/1000
assert np.min(dt)>=10 and np.max(dt)<=30
dy=np.diff(mid,axis=1)*1.e4/unit[:,None]
b=9+150*np.sum(dy*dy/dt,axis=1);a=2+23/2
f1=gammaincc(a,b/3);f2=gammaincc(a,b/27)
post=np.c_[f1,f2-f1,1-f2]
def states(tape):
 # Replay reset levels in exact integer price units. Match R12 float orientation.
 px=tape[:,1:].sum(1);m=px[0];sg=tot=f=0;center=repeat=False
 for q in px[1:]:
  v=(q-m)*10000
  sign=int(v>=m)-int(v<=-m)
  if not f and sign:f=sign
  if f and not sign:center=True
  if center and sign==f:repeat=True
  r=v-sg*m; k=(abs(r)//m)*(1 if r>0 else -1)
  sg+=k;tot+=abs(k)
 assert abs(v-sg*m)<m and tot>=abs(sg)
 p=(tape[:,1:]/1e5).mean(1)
 z=(p-p[-1])*(1.e4/p[-1])
 first=lambda u:u.argmax()if u.any()else len(u)
 s=first(z-z[0]<=-1)-first(z-z[0]>=1)
 orient=np.sign(s) if s else np.sign(-z[0])
 code=int(orient>0)+2*int(repeat or tot>abs(sg))
 return [code,f,tot,sg,int(repeat),int(tot>abs(sg)),int(orient)]
state=np.array([states(q)for q in raw]);code=state[:,0]
data=read(P(os.getenv('SAMPLE',D.parents[1]/'evidence/sample.npz')),'d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a')
assert all(not np.intersect1d(t//3600000,data[k+'_t']//3600000).size for k in 'TAYXWZ')
common={k:data[k]for k in ('V','M','alpha','beta')}
for k in 'BCF':
 keep=np.repeat(np.array([i[2]==k for i in clock]),4);sub=keep[ix]
 fields=dict(t=t[keep],ix=np.cumsum(keep)[ix[sub]]-1,post=post[sub],cost=spread[sub],code=code[sub],age=age[sub],
             due_mid=unit[sub],state=state[sub],fresh=p['fresh'].repeat(4)[keep])
 common.update({k+'_'+s:v for s,v in fields.items()})
 print(k,keep.sum(),sub.sum(),sum(fields['fresh'][fields['ix']]),float(fields['cost'].min()),float(fields['cost'].max()))
if len(sys.argv)==1:
 np.savez_compressed(D/'states.npz',**common)
else:
 doc=np.load(P(sys.argv[1]))
 assert np.array_equal(ix,doc['ix']) and np.array_equal(doc['anchor'],p['anchor']) and doc['z'].shape==(935,9)
 for k in 'BCF':
  sub=np.repeat(np.array([i[2]==k for i in clock]),4)[ix]
  common[k+'_z']=doc['z'][sub,:7].astype(float)
  common[k+'_act']=doc['z'][sub,7:].astype(float)
 np.savez_compressed(D/'new.npz',**common)
