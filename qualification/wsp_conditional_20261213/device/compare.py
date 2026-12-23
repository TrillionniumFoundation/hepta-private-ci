"""Paired mean-day comparisons. Slots within a common date never treated as independent."""
import os,io,json,sys,hashlib
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np
cfg=json.load(sys.stdin);d=Path(cfg['workspace']);buf=(d/'private.npz').read_bytes()
assert __debug__ and hashlib.sha256(buf).hexdigest()==cfg['settled']
data=np.load(io.BytesIO(buf))
y=data['y'][:,0];p=data['part'];day=data['day']
B=(p=='B')&(y>=0)
prob=(np.bincount(y[B],minlength=7)+.5)/(B.sum()+3.5)
rows={'constant':np.tile(np.log(prob),(len(y),1))}
for file,methods in [('experiments',['base','joint_2.0','shuffle_2.0','adam_ce_2.0']),('refine',['prior_ls_2.0','pgd_ce_2.0','warm_pgd_ce_2.0']),('native',['native_2.0'])]:
 b=np.load(d/(file+'.npz'));assert np.array_equal(b['y'],y)
 for method in methods:
  j=list(b['names']).index(method)
  assert hashlib.sha256(b['weights'][j].tobytes()).hexdigest()==json.loads(str(b['summary']))[j]['sha']
  rows[method]=b['z'][j].astype(float)
names=list(rows)
tests=[(4,0),(2,1),(2,3),(2,4),(2,6),(5,6),(7,6),(8,6),(8,5),(8,1),(8,0),(6,0)]
z=np.stack(list(rows.values()))
def assess(mask):
 result=[]
 for h in sorted(set(day[mask])):
  ids=np.where(mask&(day==h))[0];r=z[:,ids];c=y[ids]
  nll=(np.logaddexp.reduce(r,-1)-r[:,np.arange(len(c)),c]).mean(1)
  hit=(r.argmax(2)==c).mean(1)
  timing=(r-r.mean(1,keepdims=True))[:,np.arange(len(c)),c].mean(1)
  result.append(np.stack([nll,hit,timing],1))
 base=np.stack(result)
 a=np.stack([base[:,i]-base[:,j]for i,j in tests],axis=1)
 n=len(base);a=a.reshape(n,-1)
 rng=np.random.default_rng(20261213)
 w=rng.multinomial(n,[1./n]*n,30000)/n
 lo,hi=np.quantile(w@a,[.025,.975],axis=0)
 def flip(a):
  r=np.linalg.norm(a,axis=0);a=np.divide(a,r,out=np.zeros_like(a),where=r>1.e-14);m=len(a)
  target=abs(a.sum(0));count=0
  for i in range(0,1<<m,1024):
   s=1-2*((np.arange(i,min(i+1024,1<<m))[:,None]>>np.arange(m))&1)
   count+=(abs(s@a).max(1)[:,None]>=target[None,:]-1.e-12).sum(0)
  return count/(1<<m)
 adj=flip(a);paired=flip(np.add.reduceat(a,np.arange(0,n,2),axis=0))
 out=np.stack([a.mean(0),lo,hi,adj,paired,a.min(0),a.max(0)],1).reshape(len(tests),3,7)
 return {names[i]+' minus '+names[j]:dict(zip(['loss','accuracy','centered_logit'],v.tolist()))for (i,j),v in zip(tests,out)}
sel=(p=='F')&(y>=0)
print(json.dumps(dict(header=['delta','lo','hi','adjusted','paired_days','min','max'],F=assess(sel),later=assess(sel&(day>max(day[p=='C'])))),allow_nan=False))
