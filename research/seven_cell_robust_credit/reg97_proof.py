"""Recover exact nonnegative linear dependencies. Solver outputs only suggest a support."""
from fractions import Fraction as F
from functools import reduce
from math import gcd,lcm
from pathlib import Path
from scipy.optimize import linprog
from scipy.linalg import qr
import numpy as np
import json,sys
from reg97_lp import matrices
from lineage_source import check,digest,wire


def solve(rows):
    # Rows of the linear system include the RHS. Pivoting and elimination use rationals.
    m=[[F(x) for x in row] for row in rows]
    n=len(m)
    for j in range(n):
        p=next(i for i in range(j,n) if m[i][j])
        m[j],m[p]=m[p],m[j]
        lead=m[j][j]
        m[j]=[x/lead for x in m[j]]
        for i in range(j+1,n):
            v=m[i][j]
            if v:
                m[i]=[u-v*w for u,w in zip(m[i],m[j],strict=True)]
    z=[F(0)]*n
    for i in reversed(range(n)):
        z[i]=m[i][-1]-sum(m[i][j]*z[j] for j in range(i+1,n))
    scale=lcm(*(a.denominator for a in z))
    integers=[int(x*scale) for x in z]
    common=reduce(gcd,integers)
    return [x//common for x in integers]


def obstruction(h,y):
    labels=list(map(int,y))
    count=max(labels)+1
    rows=[(i,k) for i,r in enumerate(labels) for k in range(count) if k!=r]
    width=h.shape[1]
    # Columns for the last class follow from all other classes.
    a=np.array([[h[i,b]*((labels[i]==c)-(k==c)) for b in range(width) for c in range(count-1)]
                for i,k in rows])
    eq=np.r_[a.T,np.ones((1,len(rows)))]
    rhs=np.r_[np.zeros(a.shape[1]),1.]
    suggested=linprog(np.zeros(len(rows)),A_eq=eq,b_eq=rhs,bounds=(0,None),method="highs-ds")
    check(suggested.success)
    support=np.flatnonzero(suggested.x>1.e-10).tolist()
    selected=qr(eq[:,support].T,pivoting=True,mode="economic")[2][:len(support)].tolist()
    system=[[float(eq[i,j]) for j in support]+[float(rhs[i])] for i in selected]
    weights=solve(system)
    check(min(weights)>0)
    # Full exact verification, including the omitted class.
    sums=[[F(0)]*width for _ in range(count)]
    for index,value in zip(support,weights,strict=True):
        i,rival=rows[index]
        for j,v in enumerate(h[i]):
            t=value*F(float(v))
            sums[labels[i]][j]+=t
            sums[rival][j]-=t
    check(all(t==0 for r in sums for t in r))
    return dict(width=width,classes=count,terms=len(weights),items=[[i,str(v)] for i,v in zip(support,weights)],
                feature_digest=digest([[float(v).hex() for v in r] for r in h]))


def prove():
    table=json.loads(Path("reg97_lp.json").read_bytes())["rows"]["8"]
    special=[r["seed"] for r in table if r["status"]=="zero"]
    check(len(special)==4)
    results={}
    for seed in special:
        _,_,_,h,u,y,_=matrices(8,seed)
        results[seed]=dict(labels=y.tolist(),fixed=obstruction(u.astype(float)/4096,y),
                           real=obstruction(h,y))
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(wire(prove()))
