"""Independent integer enclosure of a binary64 episode mixture, exactly renormalized."""
from fractions import Fraction as F
from ...reproduce import require
from ..incremental.pool import Pool,Side


def integers(w):
    ratio = [float(x).as_integer_ratio() for x in w]
    scale = max(d for _,d in ratio)
    mass = [n*(scale//d) for n,d in ratio]
    require(min(mass)>=0 and sum(mass)>0,"mixture")
    return mass


def enclose(batches,w):
    weights = integers(w)
    points = sorted({x for rows in batches.values() for _,r in rows for x in r["payoff"]})
    pool = Pool(points)
    bounds = [Side(points,pool.scale) for _ in range(2)]
    for updates,v in zip(batches.values(),weights,strict=True):
        for i,r in updates:
            pool.update(i,r)
        for source,dest in zip((pool.lower,pool.upper),bounds):
            dest.calls += source.calls*v
            if v:
                for j,value in enumerate(source.levels):
                    if value:
                        dest.point(j,value*v)
    n = len(pool.rows)*sum(weights)
    lo,hi = [b.metrics(n) for b in bounds]
    result = {k:(lo[k],hi[k]) if k in ("J","mean") else (hi[k],lo[k]) for k in lo}
    require(all(0<=b-a<F(1,10**18) for a,b in result.values()),"width")
    return result


def certify(batches,boxes,w,estimate):
    box = enclose(batches,w)
    opt = max(boxes.values(),key=lambda b:b["J"][0])["J"]
    gap = (max(F(0),opt[0]-box["J"][1]),opt[1]-box["J"][0])
    mass = integers(w)
    chord = sum(v*b["J"][1] for v,b in zip(mass,boxes.values(),strict=True))/sum(mass)
    require(box["J"][0]<=chord and abs(estimate-float(box["J"][0]))<1e-11,"mixture value")
    return dict(metrics={k:list(map(str,v)) for k,v in box.items()},
                J=float(box["J"][0]),gap=list(map(str,gap)),gap_at_most=float(gap[1]),
                chord_upper=str(chord))
