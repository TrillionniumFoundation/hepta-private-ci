"""Discover forced ties and project each original head, preserving all non-pivot free coordinates."""
from fractions import Fraction
from math import gcd,lcm
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

from . import core as g

c,m,r,check=g.c,g.m,g.r,g.check
CAP=g.CAP


def primitive(v):
    scale=gcd(*v)
    return v if not scale else [k//scale for k in v]


def eliminate(rows,order):
    rows=[list(map(int,v)) for v in rows]
    pivots=[]
    for j in order:
        i=len(pivots)
        selected=next((k for k in range(i,len(rows)) if rows[k][j]),None)
        if selected is None:
            continue
        rows[i],rows[selected]=rows[selected],rows[i]
        s=1 if rows[i][j]>0 else -1
        rows[i]=primitive([s*k for k in rows[i]])
        for k in range(len(rows)):
            if k!=i and rows[k][j]:
                l=rows[i][j]
                b=rows[k][j]
                rows[k]=primitive([l*x-b*y for x,y in zip(rows[k],rows[i],strict=True)])
        pivots.append(int(j))
    check(not any(any(z) for z in rows[len(pivots):]))
    return pivots,rows[:len(pivots)]


def integerize(values):
    raw=[Fraction(float(x)).limit_denominator(1000000) for x in values]
    denominator=lcm(*(v.denominator for v in raw))
    return primitive([int(x*denominator) for x in raw])


def forced(a,h):
    active=set(int(j) for j in np.flatnonzero(h==0))
    known=set()
    proofs=[]
    while active-known:
        # The optimum may be non-unique. Only nonnegative integer row identities count.
        objective=[-int(j in active-known) for j in range(len(h))]
        result=linprog(objective,A_eq=np.vstack([a.T,np.ones(len(h))]),
            b_eq=[0]*a.shape[1]+[1],method="highs")
        if not result.success or result.fun>=-1e-9:
            break
        coeff=integerize(result.x)
        terms=[[i,v] for i,v in enumerate(coeff) if v]
        if not terms or any(v<0 or i not in active for i,v in terms):
            break
        if any(sum(int(col[i])*v for i,v in terms) for col in a.T):
            break
        rows={i for i,_ in terms}
        if not rows-known:
            break
        known|=rows
        proofs.append(terms)
    return proofs,sorted(known)


def strict(a,zero,pivots):
    w=a.shape[1]
    margin=np.ones(len(a),np.int64)
    margin[zero]=0
    price=np.full(w,16.)
    price[pivots]=1.
    result=linprog(np.r_[price,price],A_ub=np.c_[-a,a],b_ub=-margin,method="highs")
    if not result.success:
        return None
    u=integerize(result.x[:w]-result.x[w:])
    if max(map(abs,u))>CAP:
        return None
    z=np.array(u,np.int64)
    gain=a@z
    if not (gain>=margin).all() or gain[zero].any():
        return None
    return z


def update(q,a,h,d,u,pivots,basis):
    check(abs(q).max()<=CAP and abs(u).max()<=CAP)
    # Enforce a conservative bound on each matrix product before using signed int64.
    base=q.copy()
    remainder=np.zeros(len(q),bool)
    if pivots:
        check(max(abs(v) for row in basis for v in row)<1<<18)
        E=np.array(basis,np.int64)
        diag=E[np.arange(len(pivots)),pivots]
        check((diag>0).all() and np.array_equal(E[:,pivots],np.diag(diag)))
        correction,rest=np.divmod(q@E.T,diag)
        remainder=rest.any(axis=1)
        base[:,pivots]-=correction
    check(abs(base).max()<1<<52)
    gain=a@u
    variable=gain>0
    check(gain.min()>=0)
    gap=h-base@a.T
    failed=(gap[:,~variable]>0).any(axis=1)
    t=np.maximum(0,(-((-gap[:,variable])//gain[variable])).max(axis=1,initial=0))
    oversized=t>((1<<60)//int(abs(u).max()))
    out=base+np.where(oversized,0,t)[:,None]*u
    invalid=oversized|(np.max(abs(out),axis=1)>CAP)
    fallback=invalid|remainder|failed
    out[fallback]=d
    return out,dict(divisibility=int(remainder.sum()),capacity=int(invalid.sum()),
            fixed=int(failed.sum()),fallback=int(fallback.sum()))


def rowrank(rows,n):
    return len(eliminate(rows,range(n))[0])


def directions(a,h,forced_ids):
    order=range(85)
    results=[]
    basis=a[forced_ids]
    for name,ordering in [("first",order),("last",reversed(order))]:
        pivots,reduced=eliminate(basis,ordering)
        for price in ("flat","pivot"):
            u=strict(a,forced_ids,pivots if price=="pivot" else [])
            results.append((name+"_"+price,pivots,reduced,u))
    return results


def process(q,d,keys,sink):
    start=c.tick()
    a,h,_=g.table(keys,d)
    proofs,mandatory=forced(a,h)
    basis=a[mandatory]
    rank=rowrank(basis,85)
    distinct=np.unique(q,axis=0)
    projected=rowrank(basis@distinct.T,len(distinct))
    check(projected<=rank)
    offline=directions(a,h,mandatory)
    times=dict(offline=c.time_since(start))
    rows={}
    for name,pivots,reduced,u in offline:
        check(len(pivots)==rank)
        if u is None:
            rows[name]=None
            continue
        now=c.tick()
        out,states=update(q,a,h,d,u,pivots,reduced)
        online=c.time_since(now)
        now=c.tick()
        cost=g.description(q,out,a,h)
        sink.write(out.astype("<i4").tobytes())
        rows[name]=dict(pivots=pivots,profile=cost,status=states,direction=u.tolist())
        times[name]=dict(update=online,validate_write=c.time_since(now))
    return dict(forced=mandatory,proofs=proofs,rank=rank,shared_lower=projected,proposals=rows),times


def run(repo,reference,archive):
    start=c.tick()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    costs=dict(setup=c.time_since(start))
    result={}
    with archive.open("xb") as out:
        for mode in m.MODES:
            result[mode],costs[mode]=process(q,r.direction(mode),r.keys_for(cases,mode),out)
    digest=g.sha256(archive.read_bytes()).hexdigest()
    costs["total"]=c.time_since(start)
    return dict(digest=digest,results=result),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
