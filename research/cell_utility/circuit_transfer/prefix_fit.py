"""Freeze exact score priors independently of target demands or feedback."""
from bisect import bisect_right
import json
import sys

from hub_fit import transfers
from verified_graph import validate,require


def score(r,tail):
    return r-2-(5*max(-r-64,0) if tail else 0)


def fit(p,idx):
    result = []
    require(len(p.clients)==10,"paired")
    for i,row in enumerate(p.responses):
        buckets = [[] for _ in range(5)]
        for k in idx:
            y,c = row[k]
            require(1<=c<=250 and y in (0,1),"range")
            if not y:
                buckets[bisect_right((16,32,64,128),c)].append(k)
        pooled = sum(buckets,[])
        n = len(pooled)
        for q in buckets:
            entry = [n*(32+len(q))]
            for tail in (False,True):
                sums = []
                for j,col in enumerate(p.responses):
                    def add(items):
                        return sum(score(200*col[t][0]-col[t][1],tail) for t in items)
                    sums.append(0 if i==j else n*add(q)+32*add(pooled))
                entry.append(sums)
            result.append(entry)
    return result


def run(root):
    _,panels = validate(root)
    return {k:fit(p,idx) for k,p,idx,_,_ in transfers(panels)}


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,separators=(",",":")))
