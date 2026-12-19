"""Direct hidden dictionary replacement and class readout, with a reversible local cache."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
import hashlib,math,ctypes as ct,subprocess,tempfile,json
from pathlib import Path
import numpy as np
from scipy.linalg import solve
D=Path(__file__).resolve().parent
assert hashlib.sha256((D/'cases.npz').read_bytes()).hexdigest()=='118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
F=np.load(D/'cases.npz',allow_pickle=False)
X=np.ascontiguousarray(F['X'],dtype='u1')
y,owner,source,fold,prefix=F['Z'].T
y=np.ascontiguousarray(y,dtype='u1')
assert X.shape==(15607,61) and len(y)==len(X) and X.max()==1 and y.max()<27
Y=np.eye(27)[y]
A,B=np.triu_indices(61,1)
P=len(A)+62
S=sum(math.comb(61,k)for k in range(5))
T=S+P*27
def native():
 with tempfile.TemporaryDirectory()as d:
  so=Path(d)/'moments.so'
  subprocess.run(['g++','-O3','-std=c++17','-fPIC','-shared',str(D/'moments.cpp'),'-o',str(so)],check=True)
  h=ct.CDLL(str(so));assert h.width()==T
  ptr=ct.c_void_p;it=ct.c_int
  h.apply.argtypes=[ptr,ptr,ptr,it,it];h.apply.restype=None
  h.gram.argtypes=[ptr,ptr,it,ptr];h.gram.restype=None
  return h
def splits(strict=False):
 alias=np.unique(X,axis=0,return_inverse=True)[1]
 for s in range(4):
  for f in range(5):
   te=np.flatnonzero((source==s)&(fold==f))
   ok=(source!=s)&(fold!=f)&~np.isin(prefix,prefix[te])
   if strict:ok &= ~np.isin(alias,alias[te])
   tr=np.flatnonzero(ok)
   for col in [owner,source,prefix]+([alias]if strict else []):assert not np.intersect1d(col[tr],col[te]).size
   tail=np.unique(owner[tr]);np.random.default_rng(314159+s*5+f).shuffle(tail)
   blocks=[tr[~np.isin(owner[tr],tail[:5])]]+[tr[owner[tr]==u]for u in tail[:5]]
   yield 5*s+f,blocks,te
def choose(c,k):
 n=c[61].sum()
 assert n>0
 t=c[62:].astype('d')
 freq=(t+1)/(t.sum(1)[:,None]+27)
 score=((freq-c[61]/n)**2*t).sum(1)
 return np.r_[np.arange(62),62+np.argsort(-score,kind='stable')[:k]].astype('i4')
def feat(x,ids):
 j=ids[62:]-62
 return np.column_stack([x,np.ones(len(x)),x[:,A[j]]*x[:,B[j]]])
def ridge(h,c):
 h.flat[::len(h)+1]+=4.
 return solve(h,c,assume_a='pos',check_finite=False)
def rebuild(rows,k=256):
 z=[]
 for d in range(2):
  r=rows[X[rows,47]==d]
  x=X[r].astype('d');t=Y[r]
  c=np.zeros((P,27));c[:61]=x.T@t;c[61]=t.sum(0)
  for j in range(27):
   m=x[t[:,j]==1];c[62:,j]=(m.T@m)[A,B]
  ids=choose(c,k);u=feat(x,ids)
  z.append((ids,ridge(u.T@u,u.T@t)))
 return z
class Editor:
 def __init__(self,h,k=256):
  self.h=h;self.z=np.zeros((2,T),dtype='i4');self.active=np.zeros(len(X),bool);self.k=k
 def change(self,r,sign):
  if sign not in (-1,1)or r.ndim!=1 or r.dtype.kind not in 'iu' or r.min()<0 or r.max()>=len(X):raise ValueError('Rows')
  if len(np.unique(r))!=len(r) or not np.all(self.active[r]==(sign<0)):raise ValueError('State')
  x=X[r];t=y[r]
  self.h.apply(self.z.ctypes.data,x.ctypes.data,t.ctypes.data,len(t),sign)
  self.active[r]=sign>0
 def fit(self):
  model=[]
  for z in self.z:
   c=z[S:].reshape(P,27)
   ids=choose(c,self.k)
   H=np.empty((len(ids),len(ids)))
   self.h.gram(z.ctypes.data,ids.ctypes.data,len(ids),H.ctypes.data)
   model.append((ids,ridge(H,c[ids].astype('d'))))
  return model
def scores(model,rows):
 out=np.zeros((len(rows),27))
 for d,(ids,w)in enumerate(model):
  r=(X[rows,47]==d)
  out[r]=feat(X[rows[r]],ids)@w
 return out
def dump(model):
 return b''.join(a.astype(t,copy=False).tobytes()for part in model for a,t in zip(part,('<i4','<f8')))
def load(wire):
 unit=4+27*8
 assert len(wire)%(unit*2)==0
 n=len(wire)//(2*unit);out=[]
 for b in (0,n*unit):
  ids=np.frombuffer(wire,'<i4',n,b);w=np.frombuffer(wire,'<f8',n*27,b+n*4).reshape(n,27)
  assert np.array_equal(ids[:62],np.arange(62))and np.unique(ids).size==n and ids.max()<P and ids.min()>=0 and np.isfinite(w).all()
  out.append((ids,w))
 return out
if __name__=='__main__':
 h=native()
 _,blocks,te=next(splits())
 ed=Editor(h)
 for r in blocks:
  ed.change(r,1);u=ed.fit();v=rebuild(np.flatnonzero(ed.active))
  assert dump(u)==dump(v)
 print('Independently rebuilt weights match.',T)
