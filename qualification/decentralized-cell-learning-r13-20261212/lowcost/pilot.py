"""Development only. Inspect static all-onboard spectra and action-vs-wait trade-offs."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'wsp'))
from dynamic import *
import itertools
L=Path(__file__).resolve().parent
trials=list(splits(True))
def measure(z):
 p=z.argmax(1)
 a=z[:,1:].max(1)
 grid=np.array([.75,.8,.85,.9,.95,1.,1.05,1.1,1.15,1.2,1.25,1.35])
 pred=np.where(a[None,:]*grid[:,None]>z[:,0][None,:],z[:,1:].argmax(1)[None,:]+1,0)
 return list(map(int,(pred==y).sum(1)))
def stats(x,g,tag,reg=[.25,1,4,16,64]):
 zz=np.zeros((len(reg),len(y),27));x=x.astype(float)
 for i,blocks,te in trials:
  tr=np.concatenate(blocks)
  for d in np.unique(g):
   u,v=tr[g[tr]==d],te[g[te]==d]
   V=x[u];H=V.T@V;C=V.T@Y[u]
   for j,l in enumerate(reg):
    h=H.copy();h.flat[::len(h)+1]+=l
    zz[j,v]=x[v]@solve(h,C,assume_a='pos',check_finite=False)
 n=[measure(z) for z in zz]
 m=np.array(n)
 best=np.unravel_index(m.argmax(),m.shape)
 print(tag,x.shape[1],int(g.max()+1),m[:,5].tolist(),reg[best[0]],int(best[1]),int(m.max()),flush=True)
if __name__=='__main__':
 for G in [[0,47],[47],[0],[0,47,1]]:
  g=X[:,G]@(1<<np.arange(len(G)))
  for inputs in [[],[0],[1],[47],[0,47],[1,13],[0,1,13],[1,38,40],[47,1],[1,23],[23,38,40],[0,47,1,13]]:
   if set(inputs)&set(G):continue
   use=(np.isin(A,inputs)|np.isin(B,inputs))&~np.isin(A,G)&~np.isin(B,G)
   x=np.column_stack([X,np.ones(len(y)),X[:,A[use]]*X[:,B[use]]])
   stats(x,g,str(G)+str(inputs))
