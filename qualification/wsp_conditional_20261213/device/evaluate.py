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
r=np.load(directory/cfg.get('experiment','experiments.npz'))
x=r['z'].astype(float);names=list(r['names']);summary=json.loads(str(r['summary']))
assert np.array_equal(r['y'],market['y'][:,0])and np.isfinite(x).all()
assert len(set(names))==len(names)==len(x)
for wi,row in zip(r['weights'],summary):assert sha(wi.tobytes())==row['sha']
part=market['part'];y=r['y'];day=r['day'];ix=market['ix']
ids=np.arange(len(x));n=len(x)
def softmax(x):
 w=np.exp(x-x.max(-1,keepdims=True))
 return w/w.sum(-1,keepdims=True)
P=softmax(x)
beta=np.array([.014353127778658879,.15211857960919384,.22548745152495278,.25316896161095026,.14768071338654457,.1212334209066301,.04620669842602081])
alpha=.0397510467570488
M=np.array([-13,-6,-2,0,2,6,13])
G=15/16
V=G*np.array([[0,.013350944279869194,.014747962023200866],[0,.00991943882109121,.010485844488565524],[0,.005577979462883188,.005577979462883188],[0,0,0]])
def evaluate(a,mask):
 j=mask&(y>=0);z=x[:,j];k=y[j];p=a[:,j]
 labs=np.eye(7)[k];d=day[j]
 xx=np.arange(len(k));nll=-np.log(p[:,xx,k]);brier=((p-labs)**2).sum(-1)
 days=np.unique(d);group=(d[:,None]==days).astype(float)
 mean=group/group.sum(0)
 # Fixed within-day class counts. Every constant score vector gives zero.
 score=np.log(p)
 dc=score-np.einsum('id,jdc->jic',group,np.einsum('id,jic->jdc',mean,score))
 tangent=dc[:,xx,k]
 return np.stack((nll.mean(1),brier.mean(1),(p.argmax(2)==k).sum(1),(p.argmax(2)!=p[0].argmax(1)).sum(1),
          (nll@mean).mean(1),(tangent@mean).mean(1)),1),nll@mean,tangent@mean
slices=[part==u for u in 'BCF']+[(part=='F')&(day>max(day[part=='C']))]
stats=[evaluate(P,m)for m in slices];v8=[evaluate(beta+alpha*P,m)[0]for m in slices]
arms=[s['name'].rsplit('_',1)[0] for s in summary]
choice={}
for k in dict.fromkeys(arms):
 loc=[i for i,a in enumerate(arms)if a==k]
 choice[k]=min(loc,key=lambda i:stats[1][0][i,4])
def pairing(a,b):
 delta=a-b
 n=len(delta)
 s=np.arange(1<<n)[:,None]>>np.arange(n)&1
 perm=abs((1-2*s)@delta)
 boot=np.random.default_rng(131217).multinomial(n,np.full(n,1/n),30000)@delta/n
 return [delta.mean(),*np.quantile(boot,[.025,.975]),(perm>=abs(delta.sum())-1.e-12).mean(),int((delta<0).sum())]
pairs={}
for k,i in choice.items():
 for u in ('base','row','adam_mse','adam_ce'):
  if u in choice:
   j=choice[u]
   pairs[k+' vs '+u]=[pairing(stats[a][m][i],stats[a][m][j])for a in (2,3)for m in (1,2)]
raw=market['raw'].astype(float)
cost=2.e4*(raw[:,-1,2]-raw[:,-1,1])/(raw[:,-1,2]+raw[:,-1,1])
A=np.stack([np.clip(side*M-cost[:,None,None]-.1+V[ix%4,:2,None],-4,4)-V[ix%4,1:,None] for side in [1,-1]],2)
pay=market['pay']
trades={}
for tag,prob in [('raw',P),('v8',beta+alpha*P),('sym10',.9*(beta+beta[::-1])/(2*(1-alpha))+.1*P),('sym25',.75*(beta+beta[::-1])/(2*(1-alpha))+.25*P)]:
 assert abs(prob.sum(-1)-1).max()<1e-10
 adv=np.einsum('irak,nik->nira',A,prob)
 if tag=='v8':assert adv[:,:,:,0].max()<0
 policy=np.zeros((n,1248,2),'i1');policy[:,ix]=np.array([0,1,-1])[np.concatenate([np.zeros(adv.shape[:3]+(1,)),adv],-1).argmax(-1)]
 left=np.full((n,312),2);path=np.zeros((n,1248),'i1')
 for j in range(4):
  path[:,j::4]=np.where(left,np.take_along_axis(policy[:,j::4],np.maximum(0,left-1)[:,:,None],axis=2)[:,:,0],0)
  left-=abs(path[:,j::4])
 assert left.min()>=0
 for part_id,mask in zip(['B','C','F','F_later'],slices):
  days=np.unique(day[mask]);sel=ix[mask];actions=path[:,sel]
  group=np.zeros((312,len(days)))
  group[sel//4,np.searchsorted(days,day[mask])]=1
  assert (group.sum(1)<=1).all()
  def worst(v):
   byday=v@group
   return byday.sum(1)-np.sort(byday.clip(min=0),axis=1)[:,-2:].sum(1)
  strict=np.zeros(n);relative=np.zeros(n);best=None;rob=np.full(n,np.inf);nom=np.full(n,np.inf)
  for j,lag in enumerate([1,250,1000]):
   for fee in [0,.1,.25,.5]:
    u=np.zeros_like(path,dtype=float)
    u[:,sel]=np.where(actions,actions*pay[mask,j,0]-pay[mask,j,1]-fee,0)
    missing=np.isnan(u).sum(1);cash=np.nansum(u.reshape(n,-1,4),2)
    low=high=0.
    for a in u.reshape(n,-1,4).transpose(2,0,1)[::-1]:
     low=np.nan_to_num(np.clip(a+G*low,-4,4),nan=-4.)
     high=np.nan_to_num(np.clip(a+G*high,-4,4),nan=4.)
    rn=worst(low);rel=worst(low-high[0])
    pos=(missing==0)&(worst(cash)>1e-10)&(rn>1e-10)
    strict+=pos;relative+=pos&(rel>1e-10)
    rob=np.minimum(rob,rn);nom=np.minimum(nom,high.sum(1))
    if lag==250 and fee==.1:
     best=np.column_stack(((actions==1).sum(1),(actions==-1).sum(1),missing,cash.sum(1),low.sum(1),high.sum(1)))
  trades[tag+'_'+part_id]=np.column_stack((best,strict,relative,rob,nom)).tolist()
out=dict(arms=summary,choice=choice,raw=[s[0].tolist()for s in stats],v8=[s.tolist()for s in v8],counts=[[int(m.sum()),int(sum(m&(y>=0))),int(len(np.unique(day[m])))]for m in slices],pairs=pairs,trades=trades)
data=json.dumps(out,allow_nan=False,separators=(',',':')).encode()
print('BUNDLE',sha(data),base64.b64encode(zlib.compress(data,9)).decode())
