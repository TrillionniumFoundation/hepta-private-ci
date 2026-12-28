"""Replay each small infeasibility certificate with independent Fourier-Motzkin elimination."""
import json
from pathlib import Path
import sys

import numpy as np

from lineage_rule import D,GRID,PAIRS
from lineage_source import check,digest,wire
from reg52_planes import site_bound

N=len(GRID)
T=1024


def eliminate(rows):
    plus=[r for r in rows if r[-1]>0]
    minus=[r for r in rows if r[-1]<0]
    out=[r[:-1] for r in rows if not r[-1]]
    for a in plus:
        for b in minus:
            out.append(tuple(a[-1]*y-b[-1]*x for x,y in zip(a[:-1],b[:-1],strict=True)))
    return out


def empty(rows):
    return any(x<0 for x, in eliminate(eliminate(rows)))


def rebuild(d):
    # Form every endpoint and intermediate vector then evaluate the complete quadratic form.
    v=d["path"]
    B=[sum(GRID[k][i] for k in v) for i in range(6)]
    matrix=np.array([p for p,a,b in d["heads"]],dtype=np.int64).T
    totals=np.array([(a,b) for p,a,b in d["heads"]],dtype=np.int64)
    check(matrix.shape==(6,192) and matrix.min()>=0 and matrix.max()<=1024)
    check(sum(int(x) for x in totals.flat)<=504 and totals.min()>=0)
    score={}
    values={}
    for j in sorted(set(v)):
        batch=[]
        for t in range(1025):
            b=[(1024-t)*w+t*N*q for w,q in zip(B,GRID[j],strict=True)]
            check(sum(b)==6*N*T and min(b)>=0)
            weights=[x*sum(b) for x in b]+[-b[x]*b[y] for x,y in PAIRS]
            values[j,t]=tuple(sum(a*c for a,c in zip(weights,r,strict=True)) for r in d["moments"])
            batch.append(b)
        raw=np.array(batch,dtype=np.int64)@matrix
        pred=(2*raw+N*T)//(2*N*T)
        cost=pred**2@totals[:,0]+(D-pred)**2@totals[:,1]
        score.update({(j,t):z for t,z in enumerate(cost.tolist())})
    return score,values


def verify(data,answer):
    result,evidence=site_bound(data)
    check(wire(result)==wire(answer))
    cost,points=rebuild(data)
    check(len(cost)==answer["total"] and min((z,*k) for k,z in cost.items())==tuple(answer["free"]))
    at=tuple(answer["action"])
    w=answer["weight"]
    check(w[0]>0 and w[1]>=0 and w[2]>=0 and cost[at]==answer["price"])
    def evaluate(k):
        return sum(x*y for x,y in zip(points[k],w,strict=True))
    minimum=min(map(evaluate,points))
    check(evaluate(at)==minimum)
    ties=sorted(k for k in points if evaluate(k)==minimum)
    excluded=set()
    count=[0]*3
    for j,t,rivals in evidence:
        k=j,t
        rows=[]
        for other in rivals:
            if other[0]==-1:
                rows.append([(0,1,0),(0,0,1)][other[1]])
            else:
                rows.append(tuple(a-b for a,b in zip(points[tuple(other)],points[k],strict=True)))
        check(1<=len(rows)<=3 and empty(rows) and k not in excluded)
        excluded.add(k)
        count[len(rows)-1]+=1
    check(all(v>=cost[at] or k in excluded for k,v in cost.items()))
    check(len(excluded)==answer["rejections"] and answer["gain"]==data["reset"]-cost[at])
    return dict(cuts=count,ties=len(ties),deployed=ties[:3],strict_better=sum(z<cost[at] for z in cost.values()))


def run(root):
    data=json.loads((root/"reg52_source.json").read_bytes())
    outcome=json.loads((root/"reg52_planes.json").read_bytes())
    check(digest(data)=="3de46f73526aa2b1793686ce86ca75637414b59cbfcfa19e949262204ecf8a97")
    check(digest(outcome)=="16e1831c1cfca3aa2eedece55ad0173f77df6d6e415f29018022856269aa3073")
    return {s:verify(d,outcome[s]) for s,d in data.items()}


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
