"""Exact nonnegative normal cones in dimension four, including lower dimensional ties."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json

from group_complete_review import expanded
from group_credit_review import MENU,bounds
from price_memory_review import FIXED,check,total
from week_share_review import ARMS,cases

AXES = ((1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,0,1))


def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3]


def normal(a,b,c):
    p,q,r,s = a
    i,j,k,l = b
    x,y,z,w = c
    u = k*w-l*z
    v = j*w-l*y
    t = j*z-k*y
    e = i*w-l*x
    f = i*z-k*x
    g = i*y-j*x
    return q*u-r*v+s*t,-p*u+r*e-s*f,p*v-q*e+s*g,-p*t+q*f-r*g


def certificate(data,i):
    target = data[i]
    gaps = [tuple(a-b for a,b in zip(row,target,strict=True)) for j,row in enumerate(data) if j!=i]
    if any(max(t)<0 or (j<i and max(t)==0) for j,t in enumerate(gaps)):
        return None
    planes = tuple(t for t in gaps if min(t)<0)+AXES
    acc = [0]*4
    for a,b,c in combinations(planes,3):
        v = normal(a,b,c)
        if max(v)<=0:
            v = tuple(-x for x in v)
        if min(v)<0 or not any(v):
            continue
        if any(dot(v,g)<0 for g in gaps):
            continue
        for j in range(4):
            acc[j] += v[j]
        if all(dot(acc,g)>0 for g in gaps[:i]):
            check(min(range(len(data)),key=lambda j:dot(acc,data[j]))==i)
            return tuple(acc)
    return None


def points(g):
    # The engine winner is first in a tie. Keep every other menu position in order.
    order = [g["best"]]+[v for v in MENU if v!=g["best"]]
    return order,[(18*g["early"][k][0],18*g["early"][k][1],18*g["tail"][k],g["peers"][k])
                  for k in order]


def small():
    # No pure vertex of the feasible set wins strictly against BOTH earlier alternatives.
    rows = [(1,0,0,0),(0,1,0,0),(0,0,0,0)]
    check(certificate(rows,2) is not None)
    check(certificate([(0,0,0,0)]*2,1) is None)
    # Three coincident values: tie winner exists only on a face.
    rows = [(1,1,1,1),(0,2,2,2),(2,0,0,0)]
    check(certificate(rows,0) is not None and certificate(rows[::-1],2) is None)
    # Efficient but unsupported under every nonnegative weighting.
    check(certificate([(0,4,4,4),(4,0,0,0),(3,3,3,3)],2) is None)


def support(groups,solver):
    hist = Counter()
    trace = sha256()
    for g in groups:
        order,values = points(g)
        bits = [solver(values,j) for j in range(len(values))]
        trace.update(bytes(bits))
        g["reachable"] = [k for k,v in zip(order,bits,strict=True) if v]
        check(set(g["picks"])|{g["F"],g["V"]}<=set(g["reachable"]))
        hist[len(g["reachable"])] += 1
    return dict(sizes=hist,count=sum(k*v for k,v in hist.items()),trace=trace.hexdigest())


def report(label,solver):
    groups,_ = expanded(label)
    reach = support(groups,solver)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    for g,r in zip(groups,rows,strict=True):
        for s,t in (("E","best"),("F","F"),("V","V")):
            r[s] = r[g[t]]
    options = (best,"F","V")
    cheap = min(options,key=lambda a:total(rows,a,0))
    high = max(options,key=lambda a:total(rows,a,1))
    for r in rows:
        r["hard"] = r[cheap][0],r[high][1]
    return dict(reach=reach,bound=bounds(rows,groups,"reachable","hard"),
                grid=bounds(rows,groups,"picks","hard"))


if __name__=="__main__":
    small()
    result = {label:report(label,lambda q,i:certificate(q,i) is not None)
              for label in ("retention","coverage")}
    print(json.dumps(result,sort_keys=True,indent=2))
