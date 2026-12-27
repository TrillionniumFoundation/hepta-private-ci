"""Compare the stored binary coefficients by exact dyadic lifting."""
from fractions import Fraction as F
import numpy as np
from .envelope import clip


def lift(x,y):
    def items(arr):
        return [float(v).as_integer_ratio() for v in arr.flat]
    rows = [items(v) for v in (x,y)]
    unit = max(d for r in rows for a,d in r)
    def centered(arr,row):
        a = np.array([n*(unit//d) for n,d in row],dtype=object).reshape(arr.shape)
        return a-a[...,:1]
    return centered(x,rows[0]),centered(y,rows[1]),unit


def plain(e):
    # No pruning of lower or upper functions on this path.
    lows,highs,ranks = set(),set(),[]
    for label,terms in e:
        if label:
            a,b = terms[label]
            highs.add((a,b))
            ranks.extend((a-m,b-n,j<label) for j,(m,n) in enumerate(terms) if j and j!=label)
        else:
            lows.update(terms[1:])
    if not clip(ranks):
        return None
    span = clip(ranks+[(a-m,b-n,True) for m,n in lows for a,b in highs])
    if span is None:
        return None
    x,o,y,p = span
    bounds = [(x.denominator,-x.numerator,o)]
    if y is not None:
        bounds.append((-y.denominator,y.numerator,p))
    return bounds,lows,highs


def spans(panels,line,epsilon):
    a,b = line
    for ix,(window,low,high) in enumerate(panels):
        def equations():
            yield from window
            for m,n in high:
                yield m-a,n-b,not epsilon
            for m,n in low:
                yield a-m,b-n,epsilon
        iv = clip(equations())
        if iv is not None:
            yield ix,iv


def valid(iv,x):
    l,o,r,p = iv
    return (x>l or (x==l and not o)) and (r is None or x<r or (x==r and not p))


def walk(records):
    # Sort a right-hand limit after its point. Net change at an identical key is simultaneous.
    shifts = {}
    for ix,(l,o,r,p) in records:
        shifts[l,o] = shifts.get((l,o),0)+1
        if r is not None:
            shifts[r,not p] = shifts.get((r,not p),0)-1
    keys = sorted(shifts)
    total = top = 0
    x = F(0)
    for j,(v,right) in enumerate(keys):
        total += shifts[v,right]
        if total>top:
            top = total
            x = v if not right else (v+keys[j+1][0])/2 if j+1<len(keys) else v+1
    return top,x


def reverse(episodes):
    panels = [p for e in episodes if (p:=plain(e)) is not None]
    cap = max([0]+[abs(i) for p in panels for rows in p[1:] for l in rows for i in l])+1
    lines = {(cap,cap)}|{l for p in panels for l in p[2]}
    fixed = both = (0,F(1),F(0))
    def witness(n,x):
        anchor = a*x+b
        floor = max([F(-cap)*(x+1)]+[m*x+c for k,v in ivs if valid(v,x)
                                      for m,c in panels[k][1]])
        return n,x,(floor+anchor)/2
    for a,b in sorted(lines):
        ivs = list(spans(panels,(a,b),True))
        n,x = walk(ivs)
        if n>both[0]:
            both = witness(n,x)
        h = sum(valid(v,F(1)) for i,v in ivs)
        if h>fixed[0]:
            fixed = witness(h,F(1))
    n,x = walk(spans(panels,(0,0),False))
    return dict(individual=len(panels),anchors=len(lines),both=both,
                threshold=fixed,scale=(n,x,F(0)))
