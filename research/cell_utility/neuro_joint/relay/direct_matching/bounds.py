"""Integer gains are in tenths of one archived success."""
from collections import Counter
from fractions import Fraction as F
from itertools import permutations
from math import comb,factorial

from stream_owner import require


ORDERS = tuple(permutations(range(4)))


def combine(a,b):
    out = Counter()
    for i,n in a.items():
        for j,m in b.items():
            out[i+j] += n*m
    return out


def analytic(src,dst,g,z):
    need = Counter(x for x,on in zip(src,g,strict=True) if on)
    supply = Counter(x for x in dst if x is not None)
    success = Counter(x for x,y in zip(dst,z,strict=True) if y and x is not None)
    h = Counter({0:1})
    total = low = high = 0
    for x,m in need.items():
        n,s = supply[x],success[x]
        r = min(n,m)
        total += r
        low += max(0,r+s-n)
        high += min(s,r)
        if m>n:
            h = Counter()
        else:
            choices = Counter({k:comb(s,k)*comb(n-s,m-k)*factorial(m)
                               for k in range(max(0,m+s-n),min(s,m)+1)})
            h = combine(h,choices)
    unknown = sum(g)-total
    return Counter({k:v*factorial(4-sum(g)) for k,v in h.items()}),total,low,high+unknown


def task(src,dst,g,y,z):
    require(all(len(v)==4 for v in (src,dst,g,y,z)),"four trials")
    require(all(type(t) is int and t in (0,1) for row in (g,y,z) for t in row),"binary input")
    m = sum(g)
    paid = m+10*sum(a*b for a,b in zip(g,y,strict=True))
    h,matched,low,high = analytic(src,dst,g,z)
    found = Counter()
    candidates = []
    all_four = False
    for p in ORDERS:
        equal = [v is not None and v==dst[p[i]] for i,v in enumerate(src)]
        all_four = all_four or all(equal)
        hits = sum(q*b for q,b in zip(equal,g,strict=True))
        count = sum(z[p[i]]*g[i]*equal[i] for i in range(4))
        candidates.append((hits,count,count+m-hits))
        if hits==m:
            found[count] += 1
    n = max(r[0] for r in candidates)
    require((matched,low,high)==(n,min(t for r,t,_ in candidates if r==n),
                                 max(t for r,_,t in candidates if r==n)),"partial bounds")
    require(all_four==(None not in src and Counter(src)==Counter(dst)),"all four")
    require(h==found and bool(h)==(matched==m),"ordered hypergeometric")
    fixed,a,b = candidates[0]
    def gain(count):
        return 10*count-paid
    hist = Counter({gain(k):v for k,v in h.items()})
    observed = lambda shift:gain(sum(g[i]*z[(i-shift)%4] for i in range(4)))
    return dict(count=m,feasible=bool(hist),hist=hist,four=all_four,fixed=fixed,maximum=matched,
                identity=(gain(a),gain(b)),partial=(gain(low),gain(high)),
                observed=observed(0),shift=observed(1))


def describe(hist,n):
    total = sum(hist.values())
    pos = sum(v for k,v in hist.items() if k>0)
    zero = hist[0]
    expected = F(sum(k*v for k,v in hist.items()),total)
    return dict(tasks=n,assignments=total,positive=pos,zero=zero,negative=total-pos-zero,
                probability=float(F(pos,total)),low=min(hist)/(40*n),high=max(hist)/(40*n),
                mean=float(expected/(40*n)))


def summarize(rows):
    feasible = [v for v in rows if v["feasible"]]
    total = sum(v["count"] for v in rows)
    used = sum(v["count"] for v in feasible)
    audit = None
    if used:
        hist = Counter({0:1})
        expected = F(0)
        for r in feasible:
            dist = r["hist"]
            hist = combine(hist,dist)
            expected += F(sum(k*v for k,v in dist.items()),sum(dist.values()))
        require(min(hist)==sum(min(v["hist"]) for v in feasible) and
                max(hist)==sum(max(v["hist"]) for v in feasible),"sharp extrema")
        require(F(sum(k*v for k,v in hist.items()),sum(hist.values()))==expected,"convolution mean")
        audit = describe(hist,len(feasible))
    fields = {}
    for key,mode in (("fixed","identity"),("maximum","partial")):
        paired = sum(v[key] for v in rows)
        values = [sum(r[mode][i] for r in rows) for i in range(2)]
        require(values[1]-values[0]>=10*(total-paired),"unknown width")
        fields[key] = dict(matched=paired,unknown=total-paired,fraction=(total-paired)/total if total else None,
                           low_units=values[0],high_units=values[1],low=values[0]/(40*len(rows)),
                           high=values[1]/(40*len(rows)))
    return dict(tasks=len(rows),switches=total,switch_tasks=sum(bool(v["count"]) for v in rows),
                all_four=sum(v["four"] for v in rows),impossible=len(rows)-len(feasible),
                affected=total-used,feasible_switch_tasks=sum(bool(v["count"]) for v in feasible),
                feasible_switches=used,conditional=audit,**fields)


def source_covariance(g,y):
    """Original row selection is fixed under random partner permutation."""
    require(len(g)==len(y)==4,"four trials")
    return F(4*sum(a*b for a,b in zip(g,y,strict=True))-sum(g)*sum(y),16)
