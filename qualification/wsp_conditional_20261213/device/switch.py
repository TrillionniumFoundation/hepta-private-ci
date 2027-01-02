"""Compile a fixed slot-and-rights routing table over three frozen readouts and wait.
The F-informed shortlist means even the earlier panels are retrospective diagnostics.
"""
from pathlib import Path
import sys,hashlib,json,zlib,base64,itertools,io,os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
cfg=json.load(sys.stdin);root=Path(cfg['workspace'])
buf=(root/'private.npz').read_bytes()
assert __debug__ and hashlib.sha256(buf).hexdigest()==cfg['settled']
a=np.load(io.BytesIO(buf));ix=a['ix'];p=a['part'];d=a['day'];cash=a['pay']
def get(name,key):
 f=np.load(root/(name+'.npz'))
 assert np.array_equal(f['y'],a['y'][:,0])
 z=f['z'][list(f['names']).index(key)].astype(float)
 v=np.exp(z-z.max(1,keepdims=True));return v/v.sum(1,keepdims=True)
beta=np.array([.014353127778658879,.15211857960919384,.22548745152495278,.25316896161095026,.14768071338654457,.1212334209066301,.04620669842602081])
P=np.stack([get('timing','return_1.5'),get('timing','returnreverse_1.5'),.1*get('experiments','row_0.0258')+.9*(beta+beta[::-1])/2/(1-.0397510467570488)])
assert abs(P.sum(2)-1).max()<1.e-10
M=np.array([-13,-6,-2,0,2,6,13]);G=15/16
V=G*np.array([[0,.013350944279869194,.014747962023200866],[0,.00991943882109121,.010485844488565524],[0,.005577979462883188,.005577979462883188],[0,0,0]])
raw=a['raw'].astype(float);c=2.e4*(raw[:,-1,2]-raw[:,-1,1])/(raw[:,-1,2]+raw[:,-1,1])
A=np.stack([np.clip(side*M-c[:,None,None]-.1+V[ix%4,:2,None],-4,4)-V[ix%4,1:,None] for side in [1,-1]],2)
adv=np.einsum('irak,nik->nira',A,P)
pi=np.zeros((4,1248,3),dtype='i1');pi[1:,ix,1:]=np.array([0,1,-1])[np.concatenate([np.zeros(adv.shape[:3]+(1,)),adv],-1).argmax(-1)]
def stress(paths,slots):
 # Use just the states bearing a choice. Wait-only hours have exactly zero value.
 days=np.unique(d[slots]);ii=ix[slots]
 assert np.array_equal(ii,np.sort(ii))
 out=[]
 for row in paths:
  inds=slots[row!=0];act=row[row!=0]
  ids=ix[inds]
  key={};result=dict(call=int((act==1).sum()),put=int((act==-1).sum()),ok=False,margin=0.)
  if not len(inds):out.append(result);continue
  if not np.isfinite(cash[inds]).all():
   result['margin']=-1.e6;out.append(result);continue
  obs=act[:,None]*cash[inds,:,0]-cash[inds,:,1]-.5
  H=np.zeros((312,4,3));H[ids//4,ids%4]=obs
  U=0.
  for k in range(3,-1,-1):U=np.clip(H[:,k]+G*U,-4,4)
  def worst(y):return float((y.sum(0)-np.maximum(0,np.sort(y,axis=0)[-2:]).sum(0)).min())
  m=np.zeros((len(days),312));m[np.searchsorted(days,d[inds]),ids//4]=1
  wc=worst(m@H.sum(1));wu=worst(m@U)
  result.update(worst_cash=wc,worst_utility=wu,margin=min(wc,wu),ok=bool(wc>1.e-10 and wu>1.e-10 and act.min()<0<act.max()))
  out.append(result)
 return out
def run(tables):
 # Enumerate every policy bit. Deduplicate equal full paths before settlement.
 slots=np.where(np.any(pi[:,ix],axis=(0,2)))[0];active=ix[slots]
 records=[];result={}
 for k in ('B','C','F'):
  mask=p[slots]==k;js=slots[mask]
  path=np.zeros((len(tables),len(js)),'i1')
  for j,ind in enumerate(ix[js]):
   if j==0 or ind//4!=ix[js[j-1]]//4:remain=np.full(len(tables),2,dtype='i1')
   which=tables[np.arange(len(tables)),(ind%4)*2+np.maximum(0,remain-1)]
   path[:,j]=pi[which,ind,remain]
   remain-=abs(path[:,j])
  assert len(js)>0
  unique,inv=np.unique(path,axis=0,return_inverse=True)
  s=stress(unique,js)
  ok=np.array([r['ok']for r in s])[inv.ravel()]
  q=np.array([r['margin']for r in s])[inv.ravel()]
  result[k]=dict(active=len(js),paths=len(s),distinct_pass=sum(r['ok']for r in s),passing=int(ok.sum()),ceiling=float(q.max()))
  records.append((ok,q,inv.ravel(),s))
 out={}
 for name,parts in [('BC',[0,1]),('F',[2]),('BCF',[0,1,2])]:
  pos=np.logical_and.reduce([records[i][0] for i in parts]);score=np.minimum.reduce([records[i][1]for i in parts])
  j=int(np.lexsort((np.arange(len(tables)),(tables!=0).sum(1),-score,~pos))[0])
  out[name]=dict(passing=int(pos.sum()),picked_score=float(score[j]),nonzero=int((tables[j]!=0).sum()),other=[r[m[j]] for _,_,m,r in records])
 return dict(tables=len(tables),panels=result,joint=out)
t=np.array(list(itertools.product(range(4),repeat=8)),dtype='i1')
print(json.dumps(run(t)))
