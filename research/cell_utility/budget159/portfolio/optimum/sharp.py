"""Find strict separation between selected and other columns, then check over rationals."""
from fractions import Fraction as F
from itertools import chain
import numpy as np
from ...dominance.replay import models
from ...shared.train import parse,save
from ...reproduce import read,require
from ..train import HERE
from .check import data,verify
from .cover import certificate


def separate(rows,ids):
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    m,n = len(rows),len(rows[0])
    winners = [max(ids,key=r.__getitem__) for r in rows]
    bounds = []
    for i,r in enumerate(rows):
        w = winners[i]
        bounds.append((max((r[j] for j in ids if j!=w),default=F()),r[w]))
    other = [j for j in range(n) if j not in ids]
    pairs = [(i,j) for i,r in enumerate(rows) for j in other if r[j]>0]
    # t_i, largest outside charge, separation, outside residuals
    cost = np.zeros(m+2+len(pairs))
    cost[m+1] = -1
    matrix = []
    rhs = []
    def add(d,y):
        for j,v in d.items():
            matrix.append((len(rhs),j,v))
        rhs.append(float(y))
    for j in ids:
        support = [i for i,w in enumerate(winners) if w==j]
        add(dict.fromkeys([m,m+1,*support],1),sum(rows[i][j] for i in support))
    for j in other:
        v = {m:-1}
        v.update({m+2+h:1 for h,(_,z) in enumerate(pairs) if z==j})
        add(v,0)
    for h,(i,j) in enumerate(pairs):
        add({i:-1,m+2+h:-1},-rows[i][j])
    a,b,c = zip(*matrix)
    array = coo_matrix((c,(a,b)),shape=(len(rhs),len(cost))).tocsr()
    ans = linprog(cost,A_ub=array,b_ub=rhs,method="highs",
                  bounds=[(float(lo),float(hi)) for lo,hi in bounds]+[(0,None)]*(len(cost)-m))
    require(ans.success,"no separating thresholds")
    ts = []
    for r,(lo,hi),x in zip(rows,bounds,ans.x[:m],strict=True):
        nearest = min(chain((F(),),r),key=lambda t:abs(float(t)-x))
        t = nearest if abs(float(nearest)-x)<1.e-8 else F(float(x))
        ts.append(max(lo,min(hi,t)))
    return repair(rows,ids,ts)


def repair(rows,ids,t):
    weights = [sum(max(F(),r[j]-x) for r,x in zip(rows,t,strict=True))
               for j in range(len(rows[0]))]
    pivot = min(ids,key=weights.__getitem__)
    near = [j for j,w in enumerate(weights) if abs(w-weights[pivot])<=F(1,10**8)]
    free = [i for i,(r,x) in enumerate(zip(rows,t,strict=True)) if x and x not in r]
    system = []
    for j in near:
        coeff = [F(int(rows[i][j]>t[i])-int(rows[i][pivot]>t[i])) for i in free]
        system.append(coeff+[weights[j]-weights[pivot]])
    order = []
    for pos,i in enumerate(free):
        row = next((r for r in range(len(order),len(system)) if system[r][pos]),None)
        if row is None:
            continue
        system[len(order)],system[row] = system[row],system[len(order)]
        p = system[len(order)]
        p[:] = [q/p[pos] for q in p]
        for r in system:
            if r is not p and r[pos]:
                r[:] = [x-r[pos]*y for x,y in zip(r,p,strict=True)]
        order.append(i)
    result = t.copy()
    for row,i in enumerate(order):
        result[i] += system[row][-1]
    return result


def construct(lock,rows):
    proof = []
    for k in range(1,9):
        ids = lock["groups"]["marginal"][:k]
        t = separate(rows,ids)
        gap = certificate(rows,ids,t)
        info = {str(i):r.index(x) if x in r else str(x) for i,(r,x) in
                enumerate(zip(rows,t,strict=True)) if x}
        proof.append(dict(ids=ids,exact=gap==0,slack=float(gap),thresholds=info))
    return dict(gains=lock["gains"],witnesses=proof)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        lock,rows = data(a,assets)
        folder = HERE/"optimum"
        proof = read(folder,"sharp.json") if (folder/"sharp.json").exists() else construct(lock,rows)
        verify(lock,rows,proof)
        require(all(v["exact"] for v in proof["witnesses"]),"not exact")
        save(a.out,"sharp.json",proof)
