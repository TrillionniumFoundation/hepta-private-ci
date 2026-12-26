"""Optimal extra totals in an integer-box certificate and a causal retrieval algorithm."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from sharp_precision import inverse,options,require,state,F


def one(paid):
    ns = tuple(x["n"] for x in paid)
    values = tuple(x["totals"][1]-x["totals"][0] for x in paid)
    bounds = tuple(inverse(x["gain"],x["n"],x["n"]-x["counts"].get("equal",0)) for x in paid)
    require(all(a<=v<=b for v,(a,b) in zip(values,bounds,strict=True)))
    target = state([F(v,n) for v,n in zip(values,ns,strict=True)])

    @lru_cache(None)
    def paths(selected,last):
        box = [(0,0) if i>last else ((v,v) if i in selected else pair)
               for i,(v,pair) in enumerate(zip(values,bounds,strict=True))]
        return options(box,ns)

    def shortest(indices):
        for size in range(6):
            for used in combinations(range(5),size):
                feasible = paths(used,4)
                require(target in feasible)
                if len({tuple(s[k] for k in indices) for s in feasible})==1:
                    return used
        raise ValueError("full reveal")

    optimum = shortest((0,1,2,3))
    actions = shortest((1,3))
    # A query uses the next signed total only when a predicate is unresolved.
    # New slots become visible at window indices 0, 1, 3, 4. d and e cannot
    # calibrate an earlier offer. First resolve all parent predicates.
    opened = []
    known = []
    for k,last in enumerate((0,1,3,4)):
        while True:
            runs = paths(tuple(sorted(opened)),last)
            require(all(tuple(known)==s[:k] for s in runs))
            if len({s[k] for s in runs})==1:
                known.append(next(iter(runs))[k])
                break
            if k!=2:
                pool = [(1,last)]
            else:
                q,u = known
                nr,nl = 2+q+u,5-q-u
                pool = [(7,0),(q*nl+(2-q)*nr,1),(u*nl+(1-u)*nr,2),(7,3)]
            choices = [(F(w*(bounds[i][1]-bounds[i][0]),ns[i]),-i) for w,i in pool
                       if i not in opened and bounds[i][1]!=bounds[i][0]]
            require(choices and max(choices)[0]>0)
            opened.append(-max(choices)[1])
    require(tuple(known)==target and len(actions)<=len(optimum)<=len(opened))
    return [list(actions),list(optimum),opened]


def run():
    data = Path(__file__).with_name("sharp_host_trace.json").read_bytes()
    require(sha256(data).hexdigest()=="f53e3365be4d988076a13b5c4f0e8f14d20a53dd209f9da39f465678e1eeb7fe")
    out = [one(x["prices"]) for x in json.loads(data)["records"]]
    return dict(evidence=sha256(data).hexdigest(),cases=len(out),goals=["uses","path","prefix"],
                counts=[sum(len(r[k]) for r in out) for k in range(3)],
                histogram=[Counter(len(r[k]) for r in out) for k in range(3)],
                certificates=[[i,*r] for i,r in enumerate(out) if r[2]])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
