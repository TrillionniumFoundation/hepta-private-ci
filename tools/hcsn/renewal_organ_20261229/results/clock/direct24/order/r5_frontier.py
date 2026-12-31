"""Exact controller support functions; LP is a proposer, never the certificate."""
from pathlib import Path
from fractions import Fraction as F
import sys,hashlib,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r5_direct as d
import r5_ewma as e
from r4_verify import out
SIZE=49*4*17*16
def mass(law):
    P,G,U,T=d.cells(law)
    # Entries R,L,possible extra R,possible extra L relative to a denominator of H^64.
    A=[[0]*SIZE for _ in range(4)]
    extra=d.refinements(law)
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
def features(X):
    lowers=[];uppers=[];old=[]
    for (R,L,U,V),(p,q) in X:
        lowers.append([x-y-v for x,y,v in zip(R,L,V)])
        uppers.append([x-y+u for x,y,u in zip(R,L,U)])
        old.append((p,q))
    for (R,L,U,V),_ in X:
        lowers.append([-y-v for y,v in zip(L,V)])
        uppers.append([-y for y in L])
    return lowers,uppers,old
def project(a,w):
    return [sum(k*v for k,v in zip(w,row))for row in zip(*a)]
def solve(features,old,cap,eps):
    import numpy as np
    from scipy.optimize import linprog
    # Maximize t subject to S>=.05+eps, dynamic gains>=t, cap*damage<=old.
    A=np.array(features,dtype=float)/r.DEN
    m=abs(A).max(0)>1.e-16
    b=np.array([.05+eps,0.,0.,0.]+[-x/r.DEN/cap+eps/8 for x,y in old])
    M=1.e5
    matrix=np.c_[A[:,m],np.array([0,-1,-1,-1,0,0,0,0],float)]
    q=linprog(np.r_[np.zeros(m.sum()),-M],A_ub=-M*matrix,b_ub=-M*b,
            bounds=[(0,1)]*int(m.sum())+[(None,None)],method='highs-ds',
            options={'time_limit':30.})
    if not q.success:raise RuntimeError(q.message)
    weights=np.maximum(0,-q.ineqlin.marginals)
    return [int(round(x*10**9))for x in weights],float(q.x[-1])
def bound(upper,old,weights,cap):
    assert min(weights)>=0 and sum(weights[1:4])>0
    # For any policy satisfying the floors, sum(w*net) >= .05*wS + sum(wDyn)*t.
    maxsum=F(sum(max(z,0)for z in project(upper,weights)),r.DEN)
    maxsum+=sum(F(w*b,r.DEN*cap) for w,(_,b) in zip(weights[4:],old))
    return (maxsum-F(weights[0],20))/sum(weights[1:4])
def vote(lower,w):
    v=project(lower,w)
    a=bytearray(SIZE//8)
    for j,t in enumerate(v):
        if t>0:a[j>>3]|=1<<(j&7)
    return bytes(a)
def grade(X,W):
    I=[i for i in range(SIZE) if (W[i>>3]>>(i&7))&1]
    ans=[]
    for (R,L,U,V),(p,q) in X:
        good,bad,extra,hurt=[sum(x[i]for i in I) for x in (R,L,U,V)]
        delta=(F(good-bad-hurt,r.DEN),F(good-bad+extra,r.DEN))
        rel=(F(bad,q),F(bad+hurt,p))
        ans.append(dict(net=out(delta),conditional=out(rel),
                    absolute=out((F(p,r.DEN)+delta[0],F(q,r.DEN)+delta[1]))))
    return dict(quality=ans,ones=len(I),sha=hashlib.sha256(W).hexdigest())
def data(alpha):
    with e.swap(e.Ewma(alpha) if alpha else None):
        return [mass(r.LAWS[i]) for i in d.MODES]
def explore():
    a=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    for name,alpha in [('hcsn',None),('ewma',a)]:
        X=data(alpha)
        L,U,O=features(X)
        print(name,flush=True)
        for cap in (100,50):
            for eps in (0.,.0001,.00025,.0005,.001):
                w,t=solve(L,O,cap,eps)
                upper=bound(U,O,w,cap)
                g=grade(X,vote(L,w))['quality']
                print(cap,eps,w,round(t,7),round(float(upper),7),
                  [z['net'][0] for z in g], max(z['conditional'][1] for z in g),flush=True)
if __name__=='__main__':explore()
