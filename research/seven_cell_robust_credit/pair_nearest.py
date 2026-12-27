"""Constant number of candidates for two-slope admissible rows."""
import itertools
import random

from pair_minimax import fit,require


def nearest(row,n):
    q=1<<n
    ratio=[u.as_integer_ratio() for u in row]
    den=max(b for _,b in ratio)
    src=[q*a*(den//b) for a,b in ratio]
    require(n in (24,31) and len(src) in (2,3) and min(src)>=0)
    require(sum(src)<=q*den and sum(src[:-1])*125<=122*q*den)
    best=None
    visited=0
    ranges=[range(x//den,-(-x//den)+1) for x in src[:-1]]
    for slopes in itertools.product(*ranges):
        total=sum(slopes)
        if total>q*122//125:
            continue
        errors=[x*den-t for x,t in zip(slopes,src[:-1],strict=True)]
        # Round the free center to nearest, breaking half ties down.
        r=2*src[-1]-sum(errors)
        b=max(0,min(q-total,(r+den-1)//(2*den)))
        option=(sum(map(abs,errors))+abs(2*b*den-r),(*slopes,b))
        visited+=1
        if best is None or option<best:
            best=option
    require(best is not None and best[0]<=2*den)
    return best[1],best[0]/(2*den),visited


def test(n):
    rng=random.Random(18302005+n)
    q=1<<n
    unit=16
    row_max=q*122*unit//125
    counts={"one":0,"two":0,"tried":0,"short":0,"same_score_different_words":0}
    worst=0.
    def compare(t):
        nonlocal worst
        r=tuple(x/(q*unit) for x in t)
        ref,info=fit(r,n)
        cv,cost,k=nearest(r,n)
        require(info["loss"]==cost and k<=4)
        counts["one" if len(r)==2 else "two"]+=1
        counts["tried"]+=info["tried"]
        counts["short"]+=k
        counts["same_score_different_words"]+=int(ref!=cv)
        worst=max(worst,cost)
    for a in range(2*unit):
        for b in range(2*unit):
            for c in range(unit):
                compare([a,b,c])
                compare([a,row_max-a-b,q*unit-row_max+b-c])
            compare([row_max-a,q*unit-row_max+a-b])
    for k in range(8192):
        d=rng.randrange(row_max+1)
        a=rng.randrange(d+1)
        b=rng.randrange(q*unit-d+1)
        compare([d,b] if k%2 else [a,d-a,b])
    return dict(counts,worst=worst)


if __name__=="__main__":
    import json
    print(json.dumps({n:test(n) for n in (24,31)},sort_keys=True))
