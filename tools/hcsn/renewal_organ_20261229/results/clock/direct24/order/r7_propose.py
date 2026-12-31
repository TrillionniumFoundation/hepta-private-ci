"""Analytic proposal on accepted trials only. Numerical LP/MIP output is rechecked as integers."""
from pathlib import Path
import numpy as np,sys,json
from scipy.optimize import linprog,milp,Bounds,LinearConstraint
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
def asint(y):
    s=max(1.e-30,max(abs(y)))
    return [int(round(max(0.,z/s)*1.e14))for z in y]
def farkas(M,b,A,B):
    # Candidate nonnegative separator. Exact support includes all columns.
    n=len(b)
    rows=[np.r_[-B,1.]]
    for t in range(500):
        q=linprog(np.r_[np.zeros(n),-1.],A_ub=np.array(rows),b_ub=np.zeros(len(rows)),
            A_eq=np.array([np.r_[np.ones(n),0.]]),b_eq=np.array([1.]),
            bounds=[(0,1)]*n+[(None,None)],method='highs-ds')
        if not q.success or q.fun>=-1.e-8:return None
        y=q.x[:-1]
        active=(y@A)>0
        cost=A@active-B
        if y@cost < -1.e-9:
            cert=c.dual(M,b,asint(y))
            if cert['infeasible']:return cert
            return None
        rows.append(np.r_[cost,1.])
    return None
def propose(case,W,ppm,slack=20,limits=(120,350)):
    M,b=case.constraint(W,ppm,slack)
    A=np.array(M,dtype=float)*(1e8/c.N)
    B=np.array(b,dtype=float)*(1e8/c.N)
    keep=np.max(abs(A),0)>1.
    q=linprog(np.ones(keep.sum()),A_ub=-A[:,keep],b_ub=-B,bounds=(0,1),method='highs-ds')
    if not q.success:
        cert=farkas(M,b,A,B)
        return dict(status='separated' if cert else 'unknown',ppm=ppm,slack=slack,dual=cert)
    w=asint(-q.ineqlin.marginals)
    cert=c.dual(M,b,w)
    y=np.array(w,dtype=float)
    order=np.argsort(-(y@A),kind='stable')
    for size in limits:
        ix=order[:size]
        r=milp(np.ones(size),integrality=np.ones(size),bounds=Bounds(0,1),
            constraints=LinearConstraint(A[:,ix],lb=B,ub=np.inf),
            options=dict(node_limit=2000,mip_rel_gap=0.))
        if r.x is None:continue
        ids=sorted(map(int,ix[r.x>.5]))
        V=c.apply(W,ids)
        try:check=case.validate(W,V,ppm,slack,(M,b))
        except (AssertionError,ValueError):continue
        return dict(status='candidate',ppm=ppm,slack=slack,dual=cert,width=size,check=check)
    return dict(status='unknown',ppm=ppm,slack=slack,dual=cert)
def pilot(case):
    W=c.initial()
    out=[]
    for ppm,slack in [(25,0),(25,20),(60,0),(60,20),(80,20),(100,20)]:
        before=c.summarize(case.X,W)
        old=min(v['ordinary'][0]for v in before)
        print('trigger',ppm,slack,old,flush=True)
        if old>=ppm:
            print('skip',flush=True);continue
        a=propose(case,W,ppm,slack)
        out.append(a)
        print(a['status'],a['dual'] and (a['dual']['lower_bound'],a['dual']['infeasible']),flush=True)
        if a['status']=='candidate':
            z=a['check']
            print('new',min(x['ordinary'][0]for x in z['original']),z['flips'],[x['net']for x in z['previous']],flush=True)
            W=c.apply(W,z['flips'])
    return out
if __name__=='__main__':pilot(c.Case())
