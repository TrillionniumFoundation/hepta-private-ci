"""Independent weighted path selection with linear rank constraints, no learned weights."""
from collections import Counter,defaultdict
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import Bounds,LinearConstraint,milp
from scipy.sparse import coo_matrix

import order_ceiling as oc
from order_repeat import check
import order_telecom as te


def independently(test,kind):
    if not test:
        return 0
    hist = Counter(test)
    paths = sorted(hist)
    n = len(paths)
    keys = {}
    rows,cols,vals = [],[],[]
    size = max(map(max,paths))+1
    seen = set()
    def index(key):
        return keys.setdefault(key,n+len(keys))
    for i,path in enumerate(paths):
        for t,a in enumerate(path):
            left = tuple(sorted(path[t:]))
            prev = path[t-1] if t else -1
            key = dict(remaining=left,conditional=(prev,left),transition=prev)[kind]
            for b in sorted(set(left)-{a}):
                arc = (i,key,a,b)
                if arc in seen:
                    continue
                r = len(seen)
                seen.add(arc)
                rows.extend([r]*3)
                cols.extend([index((key,a)),index((key,b)),i])
                vals.extend([1,-1,size])
    if not rows:
        return len(test)
    z = len(keys)
    A = coo_matrix((vals,(rows,cols)),shape=(len(seen),n+z)).tocsr()
    objective = [-hist[s] for s in paths]+[0]*z
    sol = milp(objective,integrality=[1]*n+[0]*z,bounds=Bounds(np.zeros(n+z),[1]*n+[size-1]*z),
               constraints=LinearConstraint(A,-np.inf,size-1),options={"mip_rel_gap":0.0,"time_limit":45})
    check(sol.success and sol.mip_gap<1e-8)
    chosen = [q for i,q in enumerate(paths) if sol.x[i]>.5]
    oc.witness(chosen,kind)
    val = sum(hist[q] for q in chosen)
    check(abs(val+sol.fun)<1e-6 and abs(val+sol.mip_dual_bound)<1e-6)
    return val


def rows(cases):
    out = {}
    for name,test in cases.items():
        values = {}
        for mode in oc.MODES[1:]:
            values[mode] = independently(test,mode)
        values["full"] = sum(max(v.values()) for v in paths_by_bag(test).values())
        out[name] = values
    return out


def paths_by_bag(test):
    result = defaultdict(Counter)
    for s in test:
        result[tuple(sorted(s))][s] += 1
    return result


def review(folder,tele):
    cases = {}
    for domain in ("airline","retail"):
        _,tests,_ = oc.source(folder,domain)
        cases.update({domain+"/"+k:v for k,v in zip(oc.NAMES,tests,strict=True)})
    telecom,_ = te.groups(tele)
    cases.update({name:v[2] for name,v in telecom.items()})
    return rows(cases)


if __name__=="__main__":
    print(te.wire(review(Path(sys.argv[1]),Path(sys.argv[2]))),end="")
