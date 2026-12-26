"""Build capped historical priors, never reading the deployment outcome in fit."""
from bisect import bisect_right
import json
import sys
from prefix_fit import score,validate,transfers
from limit_cell import LIMITS,censor


def table(p,idx,L):
    # Censor the candidate, not the original attempt computing the demand and bin.
    out = []
    values = [[score(200*y-c,True) for y,c in (censor(*r,L) for r in row)] for row in p.responses]
    for i,row in enumerate(p.responses):
        buckets = [[] for _ in range(5)]
        for k in idx:
            if not row[k][0]:
                buckets[bisect_right((16,32,64,128),row[k][1])].append(k)
        pooled = sum(buckets,[])
        n = len(pooled)
        totals = [sum(x[k] for k in pooled) for x in values]
        for q in buckets:
            a = [0 if j==i else 32*totals[j]+n*sum(z[k] for k in q)
                 for j,z in enumerate(values)]
            out.append([n*(32+len(q)),a])
    return out


def run(root):
    _,panels = validate(root)
    return {k:{str(L):table(p,idx,L) for L in LIMITS} for k,p,idx,_,_ in transfers(panels)}


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),separators=(",",":"),sort_keys=True))
