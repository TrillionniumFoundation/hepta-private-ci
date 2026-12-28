"""Exact separating bounds and an integer feasible witness in the enlarged, post-hoc simplex."""
from pathlib import Path
import sys

import numpy as np
from reg48_cpu import D,K,W,read,wire,check

Q=2**16


def fit(path,rows,free_heads):
    ids=sorted(set(path)) if not free_heads else [i for i,w in enumerate(W) if w.max()==6]
    a=np.array(rows,dtype=np.int64)
    p=W[ids]@a[:,2:].T
    n=a[:,0]+a[:,1]
    y=D*a[:,1]
    # Integer quadratic comparisons in units of 1 / D**2.
    def errors(u):
        return (u*u)@a[:,0]+((D-u)**2)@a[:,1]
    best=int(errors(p).argmin())
    mass=np.zeros(len(ids),dtype=np.int64)
    mass[best]=Q
    solution=None
    lower=0
    for step in range(513):
        num=mass@p
        q=(num+Q//2)//Q
        cost=int(errors(q))
        if solution is None or cost<solution[0]:
            solution=cost,mass.copy()
        grad=2*(n*q-y)
        # True for every point in the continuous hull, rounded after mixing.
        lower=max(lower,cost-int(grad@q)+int((p@grad).min())-int(abs(grad).sum())//2)
        check(lower<=solution[0])
        v=p@(n*num-Q*y)
        positive=np.flatnonzero(mass)
        j=int(v.argmin())
        k=int(positive[v[positive].argmax()])
        d=int(v[k])-int(v[j])
        if d<=0 or step==512:
            break
        denom=int(n@((p[j]-p[k])**2))
        check(denom>0)
        move=min(int(mass[k]),(2*d+denom)//(2*denom))
        if move*denom>=2*d or move==0:
            break
        mass[j]+=move
        mass[k]-=move
        check(mass.min()>=0 and mass.sum()==Q)
    upper,weights=solution
    return dict(witness=[[ids[j],x] for j,x in enumerate(weights.tolist()) if x],
                low=lower,high=upper,steps=step,choices=len(ids),vertex=int(errors(p[best])))


def certificate(case):
    path,m,_,rows,ref=case
    mat=W[path]
    a=np.array(rows,dtype=np.int64)
    ps=a[:,2:]@mat.T
    q=(ps.sum(1)+K//2)//K
    yes=a[:,1]
    tot=a[:,0]+yes
    d=2*(tot*q-D*yes)
    t=int(q*q@tot-2*D*(q@yes)+D*D*yes.sum())
    check(t==ref[1])
    z=ps.T@d
    v=sum(int(x)*y for x,y in zip(np.sort(z),sorted(m,reverse=True),strict=True))
    # v / W bounds a doubly stochastic redistribution. z_min permits any allocation.
    offset=t-int(d@q)-int(abs(d).sum())//2
    w=sum(m)
    restricted=offset-((-v)//w)
    flexible=offset+int(z.min())
    check(flexible<=restricted<=min(ref[0],ref[1],ref[3]))
    cells=fit(path,rows,False)
    expanded=fit(path,rows,True)
    check(expanded["low"]<=cells["high"] and cells["low"]<=ref[1])
    return dict(hard=restricted,flexible=flexible,heads=expanded,cell=cells,controls=ref)


def group(rows,g,sites):
    result={}
    for scope in ("cell","heads"):
        def gain(arm,field):
            v=[rows[j*3+g]["controls"][arm]-rows[j*3+g][scope][field] for j in sites]
            return [sum(v),sum(v)-max(v)]
        result[scope]={k:[gain(i,f) for f in ("vertex","high","low")]
                       for i,k in enumerate(("actual","reset","previous","shuffle","pure"))}
    # Any distribution in (1-alpha)H+alpha S has the following conservative lower bound.
    # H is the orbit hull and S the whole simplex. No rounding to integer until after summation.
    r=[rows[j*3+g] for j in sites if j!=3]
    floor=sum(t["hard"]-1-t["controls"][-1] for t in r)
    width=sum(t["hard"]-t["flexible"] for t in r)
    result.update(drop=3,deficit=floor,width=width)
    return result


def run(payload):
    cases=read(payload)
    rows=list(map(certificate,cases))
    return dict(rows=rows,six=[group(rows,g,range(6)) for g in range(3)],
                four=[group(rows,g,range(2,6)) for g in range(3)])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]).read_bytes())))
