"""Post-hoc graph construction from ten training sets only. Labels are never passed to the router."""
from itertools import product
from math import fsum,log2
from pathlib import Path
import sys
import numpy as np

from massive_panel import body,require
from utf8_equal import prepare
from utf8_route_search import load
from utf8_suffix import JOINED


def graph(sets):
    distributions=[]
    for words in sets:
        b=b"".join(w.encode() for w in words)
        counts=np.bincount(np.frombuffer(b,dtype=np.uint8),minlength=256)
        distributions.append([int(n)/len(b) for n in counts])
    def js(p,q):
        def half(p,q):
            return fsum(a*log2(2*a/(a+b)) for a,b in zip(p,q,strict=True) if a)*.5
        return half(p,q)+half(q,p)
    d=np.array([[js(p,q) for q in distributions] for p in distributions])
    require(d.shape==(10,10) and np.allclose(d,d.T) and (d>=0).all(),"distances")
    return d


def solve(x,edges,cfg):
    n,g,full,fixed,p,a,t=x
    first,every,until,weak,strong=cfg
    active=np.ones_like(t,dtype=bool)
    visits=n*10
    result=t.copy()
    for k in range(first,33,every):
        j=k//2-1
        scores=np.where(active,p[j],np.inf)
        lead=scores.argmin(axis=1)
        ref=scores[np.arange(len(n)),lead,None]
        allowance=np.where(edges[lead],strong,weak) if k<until else weak
        drop=(scores>ref+allowance)&active&(n>k)[:,None]
        visits-=(n-k)*drop.sum(axis=1)
        result[drop]=a[j][drop]
        active &= ~drop
    m=result.min(axis=1)
    delta=m-np.log2(np.mean(np.exp2(m[:,None]-result),axis=1))-full
    groups={s:[float(visits[i].sum()/b/10),float(delta[i].sum()/b)] for s,(i,b) in g.items()}
    u=np.array(list(groups.values()))
    require(np.all(np.isfinite(u)) and (visits>=n).all() and (visits<=10*n).all(),"scores")
    return dict(plan=cfg,worst=u.max(axis=0).tolist(),pooled=[float(visits.sum()/n.sum()/10),
        float(delta.sum()/n.sum())],fails=int((u>[.5,.02]).any(axis=1).sum())),groups


def adjacency(d):
    rank=np.argsort(np.argsort(d,axis=1,kind="stable"),axis=1,kind="stable")
    for k in (1,2,3,4):
        yield str(k),rank<=k
    for k in (.2,.4,.55,.7):
        yield str(k),d<=k


def search(x,d):
    graphs=dict(adjacency(d))
    all_rows=[]
    for name,edges in graphs.items():
        for plan in product((4,6,8),(4,8,12),(16,24,36),(4,8,12,16),(28,48,128)):
            row,_=solve(x,edges,plan)
            all_rows.append(dict(row,graph=name))
    picks={}
    for tag,eligible,axis in (("budget",[r for r in all_rows if r["worst"][0]<=.5],1),
                              ("quality",[r for r in all_rows if r["worst"][1]<=.02],0),
                              ("joint",[r for r in all_rows if not r["fails"]],0)):
        if eligible:
            r=min(eligible,key=lambda q:(q["worst"][axis],q["worst"][1-axis]))
            e=graphs[r["graph"]]
            perm=np.random.default_rng(31).permutation(10)
            picks[tag]=dict(meta=r,groups=solve(x,e,r["plan"])[1],
                    permuted=solve(x,e[perm][:,perm],r["plan"])[0],
                    none=solve(x,np.eye(10,dtype=bool),r["plan"])[0])
    return dict(distances=d.tolist(),edges={s:[np.flatnonzero(row).tolist() for row in v]
                    for s,v in graphs.items()},total=len(all_rows),
                    joint=sum(not r["fails"] for r in all_rows),selected=picks)


if __name__=="__main__":
    seq,_=prepare(*map(Path,sys.argv[2:]))
    d=graph([seq[j] for j in JOINED])
    sys.stdout.buffer.write(body(search(load(Path(sys.argv[1])),d))+b"\n")
