"""Search for concrete small metamenus. C is used throughout this capacity audit."""
from itertools import combinations,product
import json

import numpy as np

from group_colors import chromatic,simplex
from group_common import winning
from group_complete_review import expanded
from group_credit_review import bounds
from group_support import dot,points
from group_union import LABELS
from price_memory_review import FIXED,check,load,total
from week_share_review import ARMS,cases


def collect(labels,n):
    panels = {}
    grid = simplex(n)
    observed = np.zeros(len(grid),np.int64)
    choices = []
    for panel,label in enumerate(labels):
        groups,_ = expanded(label)
        rows,_ = cases(label)
        best = min((*FIXED,*ARMS),key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
        choices.extend(v[0] for q in winning(groups,rows).values() for v in q)
        for i,(g,r) in enumerate(zip(groups,rows,strict=True)):
            for k in ("F","V"):
                r[k] = r[g[k]]
            r["E"] = r[g["best"]]
            order,data = points(g)
            check(max(map(max,data))*n<2**63)
            indices = (grid@np.array(data,np.int64).T).argmin(axis=1)
            gains = np.array([int(r[a][0]<r["E"][0]) for a in order],np.int64)
            observed |= gains[indices]<<(panel*30+i)
        cheap = min((best,"F","V"),key=lambda k:total(rows,k,0))
        high = max((best,"F","V"),key=lambda k:total(rows,k,1))
        for r in rows:
            r["hard"] = r[cheap][0],r[high][1]
        panels[label] = groups,rows
    masks = {}
    for m,v in zip(observed,grid,strict=True):
        masks.setdefault(int(m),tuple(map(int,v)))
    for v in choices:
        m = 0
        for panel,(groups,rows) in enumerate(panels.values()):
            for i,(g,r) in enumerate(zip(groups,rows,strict=True)):
                m |= int(r[choose(g,v)][0]<r["E"][0])<<(panel*30+i)
        masks.setdefault(m,v)
    candidates = {}
    for m in sorted(masks,key=lambda x:(-x.bit_count(),x)):
        if not any(m&v==m for v in candidates):
            candidates[m] = masks[m]
    return candidates,panels


def choose(g,w):
    order,values = points(g)
    return order[min(range(len(order)),key=lambda j:dot(values[j],w))]


def gate(panels,witness):
    result = {}
    for label,(groups,rows) in panels.items():
        for g in groups:
            g["oracle"] = [choose(g,w) for w in witness]
        result[label] = bounds(rows,groups,"oracle","hard")
        if not result[label]["passes"]:
            return None
    return result


def cover(candidates,targets,count):
    indexed = {i:[m for m in candidates if m&(1<<i)] for i in range(60)}
    seen = set()
    def traverse(pending,path):
        if not pending:
            key = tuple(sorted(path))
            if key not in seen:
                seen.add(key)
                yield [candidates[v] for v in key]
            return
        remaining = count-len(path)
        if not remaining:
            return
        first = min((i for i in indexed if pending&(1<<i)),key=lambda i:len(indexed[i]))
        for m in sorted(indexed[first],key=lambda x:-(x&pending).bit_count()):
            if remaining==1 and pending&~m:
                continue
            yield from traverse(pending&~m,path+[m])
    for subset in targets:
        yield from traverse(sum(1<<v for v in subset),[])


def review(labels):
    previous = load("group_common.json")
    joint = load("group_union.json")
    edges = []
    blocks = []
    for i,label in enumerate(labels):
        data = previous[label]
        blocks.append(combinations([30*i+j for j in data["possible"]],24))
        edges.extend((30*i+a,30*i+b) for a,b in data["edges"])
    if len(labels)>1:
        edges.extend(joint["cross"])
    lower = joint["lower"] if len(labels)>1 else load("group_colors.json")[labels[0]]["lower"]
    subsets = [sum(v,()) for v in product(*blocks)]
    eligible = [s for s in subsets if chromatic(s,edges)==lower]
    masks,panels = collect(labels,64)
    size = 0
    for witness in cover(masks,eligible,lower):
        size += 1
        result = gate(panels,witness)
        if result is not None:
            check(len(witness)==lower)
            return dict(lower=lower,attained=True,maximal=len(masks),examined=size,results=result,
                        weights=witness)
    return dict(lower=lower,attained=False,maximal=len(masks),examined=size)


if __name__=="__main__":
    print(json.dumps({"+".join(s):review(s) for s in [LABELS,*( (l,) for l in LABELS )]},
                     sort_keys=True,indent=2))
