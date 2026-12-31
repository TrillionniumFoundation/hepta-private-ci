"""Tighter proof for primary comparator effects. Extended suffixes exist only offline."""
from pathlib import Path
import sys,hashlib,json
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r5_direct as d
import r5_ewma as e
import r5_frontier as f

def mass(law,w):
    P,G,U,T=d.cells(law)
    A=[[0]*f.SIZE for _ in range(4)]
    extra=d.refinements(law,w)
    for p,g,u in [(P,G,{})]+extra:
        for (c,b),x in p.items():
            j=(4*c+b)*17*16
            for t,v in ((0,g),(2,u)):
                for (q,z),y in v.items():
                    m=j+16*q+z
                    a,k=r.contribution(x,y)
                    A[t][m]+=a;A[t+1][m]+=k
    old=(sum(A[1]),r.DEN-sum(A[0]))
    assert old[0]<=old[1]
    return A,old

def compute(alpha,w):
    with e.swap(e.Ewma(alpha) if alpha else None):
        return [mass(r.LAWS[i],w) for i in d.MODES]

def suggest(X,k,eps,cap=100):
    import numpy as np
    from scipy.optimize import linprog
    L,U,O=f.features(X)
    A=np.array(L,dtype=float)/r.DEN
    m=abs(A).max(0)>1e-16
    b=np.array([.05+eps,0.,0.,0.]+[-x/r.DEN/cap+eps/8 for x,y in O])
    unit=np.array([0,1,1,1,0,0,0,0] if not k else [int(i==k)for i in range(8)],dtype=float)
    M=100000.
    q=linprog(np.r_[np.zeros(m.sum()),-M],A_ub=-M*np.c_[A[:,m],-unit],
              b_ub=-M*b,bounds=[(0,1)]*int(m.sum())+[(None,None)],method='highs-ds')
    assert q.success
    weights=[int(round(max(0.,-x)*1e9))for x in q.ineqlin.marginals]
    high=f.bound(U,O,weights,cap)
    if k:high*=F(sum(weights[1:4]),weights[k])
    W=f.vote(L,weights)
    g=f.grade(X,W)
    print(k,eps,weights,round(float(high),8),
          min(t['net'][0]for t in g['quality'][1:]),max(t['conditional'][1]for t in g['quality']),
          [t['absolute']for t in g['quality']],flush=True)
def pilot():
    a=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    for alpha in (None,a):
        X=compute(alpha,8)
        print(alpha,'parent intervals',[f.out((F(x,r.DEN),F(y,r.DEN)))for _,(x,y) in X],flush=True)
        for k in(0,1,3):
            for eps in (0.,.0001,.00025,.0005):suggest(X,k,eps)
if __name__=='__main__':pilot()
