"""Choose terminal deltas with explicit damage to pre-edit parents."""
from pathlib import Path
import sys,json
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_joint as j
import r5_frontier as f
import r4_exact as r
import r5_ewma as ew
import r6_h as h
def law_data(old,new,width):
    s=j.status(old,new,width)
    return [j.mass(r.LAWS[i],s,width)for i in(0,1,2,4)]
def rows(X):
    benefit=[];protect=[]
    base=[];gain=[];damage=[];old=[];U=[]
    for Y,u,M in X:
        assert M==r.DEN
        benefit.append([a+c-b-d for a,b,c,d in Y])
        protect.append([a-d for a,b,c,d in Y])
        a,b,c,d=map(sum,zip(*Y))
        base.append(b+d);gain.append(b-a);damage.append(a);old.append(a+d);U.append(u)
    return benefit+protect,base,gain,damage,old,U
def tradeoff(X,eps,threshold=.81):
    import numpy as np
    from scipy.optimize import linprog
    L,B,G,D,O,U=rows(X)
    A=np.array(L,dtype=float)/r.DEN
    i=np.max(abs(A),axis=0)>1e-16
    rhs=[threshold-B[0]/r.DEN+eps,0]+[(U[k]-G[k])/r.DEN+eps*.3 for k in(2,3)]
    rhs+=[(100*(d+u)-o)/(100*r.DEN)+eps*.1 for d,o,u in zip(D,O,U)]
    z=np.array([0.,1.,0.,0.,0.,0.,0.,0.])
    M=100000.
    q=linprog(np.r_[np.zeros(i.sum()),-M],A_ub=-M*np.c_[A[:,i],-z],b_ub=-M*np.array(rhs),
         bounds=[(0,1)]*int(i.sum())+[(None,None)],method='highs-ds')
    if not q.success:
        print('failed',eps,q.message,flush=True);return
    w=[int(round(1e9*max(0.,-v)))for v in q.ineqlin.marginals]
    W=f.vote(L,w)
    g=[j.stats(row,64,W)for row in X]
    print(eps,w,[u['absolute'][0]for u in g],
          [u['net'][0]for u in g],max(u['conditional'][1]for u in g),flush=True)
def cases():
    alpha=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    return [('fast',r,h.models()[1/32]),('ewma',ew.Ewma(alpha),ew.Ewma(.664))]
def pilot(width):
    for name,old,new in cases():
        print('start',name,flush=True)
        X=law_data(old,new,width)
        for eps in(0.,.00005,.000125,.00025,.0005,.001):
            tradeoff(X,eps)
if __name__=='__main__':pilot(8)
