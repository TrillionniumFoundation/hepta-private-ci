"""Count attainable protected intervals at a fixed cap. Histograms, not path probabilities."""
from collections import Counter
from math import comb

import numpy as np

from . import scales as s

check = s.check
SYMBOLS = {s.a.PRE:(0,1,2,3,6),s.a.POST:(0,2,3,4,6)}


def triangle(cap):
    i,j = np.triu_indices(cap+1)
    return i,j-i


def negative_cap(layer,capacity):
    positive,negative = max(layer.down),layer.down[-1]
    return max((k for k in range(capacity+1) if (capacity-k)*positive+k*negative+capacity>=layer.threshold),default=-1)


def enumerate_two(layer,codes,cap):
    # Exact fallback count and a superset of all possible unprotected errors.
    # Left pair has total at most i. Right pair and negative count have total exactly cap-i.
    low = [layer.down[k] for k in codes]
    a,b,c,d,e = low
    limit = negative_cap(layer,cap)
    x,y = triangle(cap)
    mask = x<=limit
    k,h = x[mask],y[mask]
    fallback = potential = 0
    for i in range(cap+1):
        r = cap-i
        selected = x+y<=i
        left = a*x[selected]+b*y[selected]
        right = left+x[selected]+y[selected]
        left.sort()
        right.sort()
        valid = k+h<=r
        base = k[valid]*e+h[valid]*c+(r-k[valid]-h[valid])*d
        gap = layer.threshold-base
        below = np.searchsorted(left,gap,side="right")
        definite = np.searchsorted(right,gap-r,side="right")
        strict = np.searchsorted(right,gap-r,side="left")
        fallback += int((below-definite).sum())
        potential += int((below-strict).sum())
    return fallback,potential


def decisions(layer,codes,rows):
    n = sum(rows)
    def projection(values):
        return sum(v*values[k] for k,v in zip(codes,rows,strict=True))
    floor = projection(layer.down)
    rounded = projection(layer.nearest)
    reference = s.create(54)
    hi = projection(reference.down)
    yes = hi>reference.threshold
    ambiguous = np.flatnonzero((hi<=reference.threshold)&(hi+n>reference.threshold))
    for j in ambiguous:
        full = [0]*7
        for code,col in zip(codes,rows,strict=True):
            full[code] = int(col[j])
        yes[j] = reference.exact(full)
    return dict(fallback=(floor<=layer.threshold)&(floor+n>layer.threshold),
                false_positive=(rounded>=layer.rounded)&~yes,false_negative=(rounded<layer.rounded)&yes,
                floor_positive=(floor>=layer.threshold)&~yes,floor_negative=(floor<layer.threshold)&yes)


def add(result,witness,codes,rows,layer):
    if not len(rows[0]):
        return
    evaluations = decisions(layer,codes,rows)
    for key,truth in evaluations.items():
        result[key] += int(truth.sum())
        if truth.any() and key not in witness:
            j = int(np.argmax(truth))
            histogram = [0]*7
            for code,col in zip(codes,rows,strict=True):
                histogram[code] = int(col[j])
            check(0<sum(histogram)<=s.LIMIT)
            exact = layer.exact(histogram)
            rounded = sum(w*v for w,v in zip(layer.nearest,histogram,strict=True))>=layer.rounded
            floor = sum(w*v for w,v in zip(layer.down,histogram,strict=True))
            correct = dict(fallback=layer.classify(floor+sum(histogram)*layer.unit,sum(histogram))==s.RECHECK,
                           false_positive=rounded and not exact,false_negative=not rounded and exact,
                           floor_positive=floor>=layer.threshold and not exact,floor_negative=floor<layer.threshold and exact)
            check(correct[key])
            witness[key] = histogram


def narrow(layer,codes,cap):
    # At high precision there are few tuples with floor <= threshold <= floor + length.
    # The looser bound using cap identifies all candidate pairs before checking the actual length.
    a,b,c,d,minus = [layer.down[k] for k in codes]
    x,y = triangle(cap)
    pairs = x*a+y*b
    order = np.argsort(pairs,kind="stable")
    ranked = pairs[order]
    result,witness = Counter(),{}
    for k in range(negative_cap(layer,cap)+1):
        left = layer.threshold-x*c-y*d-k*minus
        lo = np.searchsorted(ranked,left-cap,side="left")
        hi = np.searchsorted(ranked,left,side="right")
        counts = hi-lo
        if not counts.any():
            continue
        pos = np.repeat(np.arange(len(x)),counts)
        start = np.repeat(lo-np.cumsum(counts)+counts,counts)
        idx = order[start+np.arange(len(pos))]
        n = x[pos]+y[pos]+x[idx]+y[idx]+k
        valid = (n<=cap)&(pairs[idx]+n>=left[pos])
        i,j = idx[valid],pos[valid]
        result["potential"] += len(i)
        add(result,witness,codes,(x[i],y[i],x[j],y[j],np.full(len(i),k,dtype=np.int64)),layer)
    return result,witness


def low_witness(layer,codes,cap):
    # Restrict to two positive types and the negative one. Only these lower bounds are claimed.
    x,y = triangle(cap)
    result,witness = Counter(),{}
    for k in range(negative_cap(layer,cap)+1):
        keep = x+y+k<=cap
        zero = np.zeros(int(keep.sum()),dtype=np.int64)
        add(result,witness,codes,(x[keep],y[keep],zero,zero,zero+k),layer)
    return result,witness


def run(symbols,cap=s.LIMIT):
    check(1<=cap<=s.LIMIT)
    out = {}
    for mode,codes in symbols.items():
        check(codes==SYMBOLS[mode])
        columns = out[mode] = {}
        for bits in s.SCALES:
            layer = s.create(bits)
            fallback,potential = enumerate_two(layer,codes,cap)
            exact = bits>=24
            counts,witness = (narrow if exact else low_witness)(layer,codes,cap)
            if exact:
                check(counts["fallback"]==fallback and counts["potential"]==potential)
            else:
                check(counts["fallback"]<=fallback)
            errors = {k:counts[k] for k in ("false_positive","false_negative","floor_positive","floor_negative")}
            check(errors["false_positive"]+errors["false_negative"]<=potential)
            columns[str(bits)] = dict(fallback=fallback,potential=potential,errors=errors,
                                     errors_exact=exact,examples=witness,negative_cap=negative_cap(layer,cap))
    return dict(counts=out,states=comb(cap+5,5)-1,alphabet=symbols)
