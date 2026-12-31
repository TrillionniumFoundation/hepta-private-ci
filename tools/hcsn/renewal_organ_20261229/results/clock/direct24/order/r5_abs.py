from pathlib import Path
import sys,json
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_tight as t
import r5_frontier as f
import r4_exact as r
import numpy as np
from scipy.optimize import linprog
def suggest(X,floor,eps,cap=100,strict=False):
    L,U,O=f.features(X)
    A=np.array(L,dtype=float)/r.DEN
    m=abs(A).max(0)>1.e-16
    b=np.array([floor-O[0][0]/r.DEN+eps,0.,0.0002 if strict else -1.,0.0002 if strict else -1.]+[-x/r.DEN/cap+eps/8 for x,y in O])
    unit=np.array([0,1,0,0,0,0,0,0],dtype=float)
    M=100000.
    q=linprog(np.r_[np.zeros(m.sum()),-M],A_ub=-M*np.c_[A[:,m],-unit],
              b_ub=-M*b,bounds=[(0,1)]*int(m.sum())+[(None,None)],method='highs-ds')
    assert q.success
    weights=[int(round(max(0.,-x)*1e9))for x in q.ineqlin.marginals]
    high=f.bound(U,O,weights,cap)*F(sum(weights[1:4]),weights[1])
    high+=F(O[1][1],r.DEN)+(F(1,20)+F(O[0][1],r.DEN)-F(round(floor*10**5),10**5))*F(weights[0],weights[1])
    W=f.vote(L,weights)
    g=f.grade(X,W)
    print(floor,eps,weights,round(float(high),8),
          min(v['net'][0]for v in g['quality'][1:]),max(v['conditional'][1]for v in g['quality']),
          [v['absolute'][0]for v in g['quality']],flush=True)
def pilot(w):
    a=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    for alpha in (None,a):
        X=t.compute(alpha,w)
        print(alpha,'parent intervals',[f.out((F(x,r.DEN),F(y,r.DEN)))for _,(x,y) in X],flush=True)
        for target in (.805,.8095,.81,.8125):
            for eps in (0.,.0001,.00025,.0005) if not alpha else (0.,):suggest(X,target,eps,strict=not alpha)
if __name__=='__main__':pilot(10)
