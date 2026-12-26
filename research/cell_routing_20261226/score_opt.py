"""Cut generation for finite group feasibility. Numerical optimization proposes, integer checks decide."""
from collections import defaultdict
from fractions import Fraction as F
from math import lcm
from pathlib import Path
import json
import sys

import numpy as np
from scipy.optimize import Bounds,LinearConstraint,linprog,milp
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import shortest_path,dijkstra

from prefix import require
from argument_eval import read
from score_bound import active,pairs,make


def compress(u):
    ids = defaultdict(list)
    reduced = active(u.independent,u.nfeatures)
    for k,pattern in reduced.items():
        ids[pattern].append(k)
    classes = dict(enumerate(sorted(ids)))
    return classes,[ids[p] for p in classes.values()]


def network(classes):
    index = {v:i for i,v in enumerate(sorted({a for u in classes.values() for a,b,t in u}))}
    weights = defaultdict(list)
    for q,edges in classes.items():
        for a,b,t in edges:
            weights[index[a],index[b],t].append(q)
    return index,weights


def cycles(net,x):
    """Find violated cycles using shortest group costs per arc, including zero-cost edges."""
    nodes,graph = net
    best = {}
    strict = []
    for (i,j,t),q in graph.items():
        v = min((x[k],k) for k in q)
        if t:
            strict.append((i,j,v))
        if (i,j) not in best or v<best[i,j]:
            best[i,j] = v
    a,b = np.array(list(best)).T
    c = [z[0] for z in best.values()]
    g = coo_matrix((c,(a,b)),shape=(len(nodes),len(nodes))).tocsr()
    dist,via = shortest_path(g,method="D",return_predecessors=True)
    cuts = set()
    for i,j,(start,k) in strict:
        if start+dist[j,i]>=1-1e-7:
            continue
        v = i
        row = {k}
        while v!=j:
            u = int(via[j,v])
            require(u>=0,"path")
            row.add(best[u,v][1])
            v = u
        cuts.add(tuple(sorted(row)))
    return cuts


def matrix(cuts,n):
    lens = np.array([len(r) for r in cuts],dtype=np.int32)
    j = np.fromiter((k for row in cuts for k in row),np.int32)
    i = np.repeat(np.arange(len(cuts)),lens)
    return coo_matrix((np.ones(len(j)),(i,j)),shape=(len(cuts),n)).tocsr()


def lp(w,rows):
    a=matrix([r for b,r in rows],len(w))
    b=np.array([v for v,z in rows])
    r=linprog(w,A_ub=-a,b_ub=-b,method='highs-ds')
    require(r.success,'relaxation')
    return np.clip(r.x,0,1),-r.ineqlin.marginals


def tri(x,dp):
    adj=defaultdict(set)
    for i,j in dp:
        if 1.e-7<x[i]<1-1.e-7 and 1.e-7<x[j]<1-1.e-7:
            adj[i].add(j)
    out=set()
    for i in sorted(adj):
        for j in adj[i]:
            for k in adj[i]&adj.get(j,set()):
                if x[i]+x[j]+x[k]<2-1.e-7:out.add((2,(i,j,k)))
    return out


def odd(x,dp):
    n=len(x)
    ids=sorted(i for i in range(n) if 1.e-7<x[i]<1.-1e-7)
    if not ids:return set()
    pos={i:j for j,i in enumerate(ids)}
    arcs=[(pos[i],pos[j]+len(ids),max(x[i]+x[j]-1,0)) for a,b in dp if a in pos and b in pos for i,j in [(a,b),(b,a)]]
    if not arcs:return set()
    m=len(pos)
    a,b,c=map(list,zip(*arcs))
    g=coo_matrix((c,(a,b)),shape=(2*m,2*m)).tocsr()
    dist,via=dijkstra(g,directed=False,indices=np.arange(m),return_predecessors=True)
    out=set()
    for i in range(m):
        if dist[i,i+m]>=1-1.e-7:continue
        j=i+m
        nxt=[]
        while j!=i:
            nxt.append(ids[j%m])
            j=via[i,j]
            require(j>=0,"path for odd cycle")
        if len(set(nxt))==len(nxt):out.add(((len(nxt)+1)//2,tuple(sorted(nxt))))
    return out


def rounded(w,rows):
    a = matrix([row for b,row in rows],len(w))
    b = np.array([r for r,k in rows])
    r = milp(w,integrality=1,bounds=Bounds(0,1),constraints=LinearConstraint(a,b,np.inf),
             options={"mip_rel_gap":0.,"time_limit":45.})
    require(r.x is not None,"search")
    x = np.rint(r.x).astype(int)
    require(np.all(a@x>=b),"selection")
    return x


def multiples(rows,dual):
    q = [(F(float(v)).limit_denominator(100000),h,row) for v,(h,row) in zip(dual,rows,strict=True) if v>1e-7]
    den = lcm(*(v.denominator for v,h,r in q))
    out = [[int(v*den),int(h),list(map(int,r))] for v,h,r in q]
    return den,out


def find(u):
    groups,ids = compress(u)
    if not groups:
        return dict(denominator=1,terms=[],drop=[])
    w = np.array(list(map(len,ids)))
    net = network(groups)
    dp = pairs(groups)
    rows = {(1,v) for v in dp}
    for t in range(100):
        current = sorted(rows)
        x,dual = lp(w,current)
        ins = {(1,k) for k in cycles(net,x)}
        add = tri(x,dp)
        if len(add)>2000:
            add = set(sorted(add)[:2000])
        new = ins|add|odd(x,dp)
        if not new:
            break
        require(not new&rows,"cycle separation")
        dp.update(k for b,k in ins if len(k)==2)
        rows.update(new)
    else:
        raise ValueError("LP limit")
    den,terms = multiples(current,dual)
    for j in range(50):
        if j or np.max(np.abs(x-np.rint(x)))>1e-7:
            x = rounded(w,sorted(rows))
        else:
            x = np.rint(x).astype(int)
        conflicts = {(1,k) for k in cycles(net,x)}
        if not conflicts:
            break
        require(not rows&conflicts,"integer separation")
        rows.update(conflicts)
    else:
        raise ValueError("integer limit")
    return dict(denominator=den,terms=terms,drop=np.flatnonzero(x).tolist())


def build(path,work,dest):
    d,pred,_ = read(path,work)
    for level in ("dialogues","calls"):
        for kind,route in (("routed",pred),("given",d.truth)):
            u = make(d,route,level=="dialogues")
            doc = find(u)
            name = f"score_{kind}_{level}.json"
            (dest/name).write_text(json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n")
            print(name,len(doc["drop"]),len(doc["terms"]),doc["denominator"],flush=True)


if __name__=="__main__":
    build(*(Path(p) for p in sys.argv[1:]))
