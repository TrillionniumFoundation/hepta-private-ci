import numpy as np
from scipy.linalg import solve
from pathlib import Path
import time
D=Path(__file__).resolve().parents[1]
f=np.load(D/'cases.npz')
y,owner,src,fold,raw=f['Z'].T
X=f['X'].astype('d')
Y=np.eye(27)[y]
assert X[:,1].sum()==2624
starts=np.where(X[:,1])[0]
prev=np.roll(X,1,axis=0)
prev[starts]=0
sub=np.c_[X,prev[:,9:]]
prev2=np.roll(prev,1,axis=0);prev2[starts]=0
cum=np.zeros_like(X)
for i in range(len(X)):
 if X[i,1]==0:cum[i]=np.maximum(cum[i-1],X[i-1])
def rows():
 for s in range(4):
  for k in range(5):
   te=np.flatnonzero((src==s)&(fold==k));tr=np.flatnonzero((src!=s)&(fold!=k)&~np.isin(raw,raw[te]))
   yield s,k,tr,te
def gate_loss(x,g,mu,n,miny=0):
 res=np.zeros_like(Y)
 t=time.process_time()
 for s,k,tr,te in list(rows())[:n]:
  for gi in np.unique(g):
   a=tr[g[tr]==gi];b=te[g[te]==gi]
   z=x[a];G=z.T@z;G.flat[::len(G)+1]+=mu
   W=solve(G,z.T@Y[a],assume_a='pos',check_finite=False)
   res[b]=x[b]@W
 pred=res.argmax(1)
 print('%.3f'%(time.process_time()-t),np.sum(y==pred),np.sum((y==0)&(pred>0)),np.sum((y>0)&(pred==y)),len(x[0]),len(np.unique(g)),flush=True)
if __name__=='__main__':
 for tag,x in [('base',X),('lag',sub),('cum',np.c_[sub,cum[:,41:]]),('lag2',np.c_[sub,prev2[:,41:],cum[:,41:]]),('lag3',np.c_[sub,cum[:,41:],np.roll(cum,0,axis=0)[:,41:]*X[:,41:]])]:
  for g in [[47],[0,47],[0,47,1],[0,47,37],[0,47,23,1],[47,1]]:
   print(tag,g,end=' ');gate_loss(np.c_[x,np.ones(len(x))],X[:,g]@(1<<np.arange(len(g))),4,20)
