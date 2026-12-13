"""Exact rational Bernstein certificates for all 4096 cells and original FP32 defects."""
from fractions import Fraction as Q
import json
from math import floor, ceil

import numpy as np

from implicit.cell import DIGEST, RAW, TABLE, stitch
from moving.kernel import Moving
from sequence.quote import GAIN, CENTER, KAPPA


def bern(a):
    """Power to degree-three Bernstein coefficients, padding quadratics."""
    u, v, w, z = a
    return u, u+v/3, u+(2*v+w)/3, u+v+w+z


def evaluate(p, t):
    a, b, c, d = p
    return a+t*(b+t*(c+t*d))


def derivative(p):
    _, b, c, d = p
    return b*256, c*512, d*768, Q(0)


def grid(i):
    return Q(i,256)-8-Q(1,20)


def forms(i, k, p):
    # r = 1.5 * second channel; d(s*K)/ds = K + (s_i+t/256) * dK/ds
    r = tuple(v*Q(3,2) for v in p)
    w = derivative(k)
    dc = tuple(k[j]+grid(i)*w[j]+(w[j-1]/256 if j else 0) for j in range(4))
    return k, r, dc, derivative(r)


def pack(table):
    return [tuple(Q(float(x)) for x in row) for row in table]


def outward(pair, digits=12):
    a, b = pair
    p = 10**digits
    # Display as decimal strings with rational outward rounding.
    def fmt(n):
        return ("-" if n < 0 else "")+str(abs(n)//p)+"."+str(abs(n)%p).zfill(digits)
    return [fmt(floor(a*p)), fmt(ceil(b*p))]


def extrema(bounds, key, row):
    a, b = bounds.get(key, (min(row), max(row)))
    bounds[key] = min(a, min(row)), max(b, max(row))


def slopes(bounds, dc, dr):
    # rho/(1+b) is within [0, 2/(1-B)] on both time directions.
    # Use each signed step separately to sharpen the bounds.
    for sign, cap, key in ((1, Q(2), "forward"), (-1, Q(2)/(1-Q(27,4000)), "reverse")):
        a = sign*Q(3,8)
        vals = [Q(1)]+[1+a*(u+v*y) for u,v in zip(dc,dr) for y in (0,cap)]
        extrema(bounds, key, vals)


def rest(form):
    _, r, dc, dr = form
    # Grid node 2060 is 0.8 cells below s=0.
    return tuple(evaluate(f, Q(4,5)) for f in (r, dc, dr))


def counterexamples(raw, fp32=False):
    # For s=0, h=r_raw(0), rho=1, compare the left and right limiting drives.
    a, b = Q(9,40), Q(27,4000)
    h, _, _ = rest(raw[2060])
    if fp32:
        value = GAIN*float(Moving(kappa=KAPPA).channels(CENTER)[1])
        h = Q(float(np.float32(f"{value:.12f}")))
    def drive(i,t):
        k, r, _, _ = raw[i]
        z = grid(i+t)
        return z/a+z*evaluate(k,t)+(evaluate(r,t)-h)/(1+b)
    left = [drive(i,0) for i in range(len(raw))]
    right = [drive(i,1) for i in range(len(raw))]
    assert all(l < r for l,r in zip(left,right))
    jumps = [l-r for l,r in zip(left[1:],right[:-1])]
    out = {"h":str(h), "rises": sum(v>0 for v in jumps), "drops": sum(v<0 for v in jumps)}
    for sign, key in ((1, "no_root"),(-1, "two_roots")):
        selected = [(sign*(left[i]-right[i-1]),i) for i in range(1,len(raw))
                    if max(abs(left[i]),abs(right[i-1])) < Q(1,2)]
        choices = []
        for width,i in selected:
            u = (right[i-1]+left[i])/2
            if fp32:
                u = Q(float(np.float32(u)))
            slack = min(sign*(u-right[i-1]), sign*(left[i]-u))
            choices.append((slack,width,i,u))
        slack,width,i,u = max(choices)
        assert slack>0
        assert width > 0 and abs(u) < Q(1,2)
        # Count roots on ALL half-open cells (last cell may include its right end).
        assert u not in left and u not in right
        hits = [j for j,(l,r) in enumerate(zip(left,right)) if l<u<r]
        assert hits == ([] if sign>0 else [i-1,i])
        out[key] = dict(s_knot=float(grid(i)), drive_approx=float(u),
                        drive_fraction=str(u), width=float(width), root_cells=hits)
    return out


def certificate():
    raw = pack(RAW)
    actual = pack(TABLE)
    stitched = [stitch(a[:4],b[:4])+stitch(a[4:],b[4:])
                for a,b in zip(raw,raw[1:])] + [raw[-1]]
    # The certificate is over exact nodal data. Check the binary64 realization too.
    assert actual == stitched
    for x,y in zip(stitched,stitched[1:]):
        for j in (0,4):
            a,b,c,d = x[j:j+4]
            assert a+b+c+d == y[j] and b+2*c+3*d == y[j+1]
    bounds, before, orig = {}, {}, []
    for i,(old,new) in enumerate(zip(raw,stitched)):
        prev = forms(i,old[:4],old[4:])
        orig.append(prev)
        form = forms(i,new[:4],new[4:])
        if i==2060:
            r0,k0,rp = rest(form)
        slopes(before,bern(prev[2]),bern(prev[3]))
        bb = [bern(v) for v in form]
        for label, row, ref in zip(("K","r","dc","dr"), bb, prev):
            extrema(bounds, label, row)
            extrema(bounds, label+"_change", [a-b for a,b in zip(row,bern(ref))])
        slopes(bounds,bb[2],bb[3])
    for d in (bounds,before):
        assert d["forward"][0] > Q(29,100) and d["forward"][1] < Q(149,100)
        assert d["reverse"][0] > Q(51,100) and d["reverse"][1] < Q(173,100)
    assert bounds["K"][0] >= 1 and bounds["K"][1] < Q(5,4)
    assert 2*bounds["r"][0] > -Q(1,10**12) and 2*bounds["r"][1] < Q(344,100)
    # Sufficient invariant rectangle for any admitted drive, schedule, and subdivision.
    assert Q(11,10)+Q(344,100)+Q(1,10**12) < Q(455,100)
    assert Q(3,8)*bounds["K"][1] < 1
    # A = I - diag(a,b)*JF. Bound both row sums and those of adj(A).
    a,b = Q(3,8),Q(27,4000)
    lo,hi = bounds["dc"]
    lower,upper = bounds["dr"]
    assert 1+a*(lo+2*lower)>0
    top = 1+a*(hi+max(0,2*upper))
    base = 2*b*max(abs(lower),abs(upper))
    assert max(top+a,1+b+base)<Q(186,100)
    assert max(1+b+a,top+base)/bounds["forward"][0]<Q(514,100)
    assert Q(186,100)*Q(514,100)<Q(957,100)
    assert Q(3,20)/bounds["forward"][1]>Q(1,10)
    assert Q(3,4)/bounds["forward"][0]<Q(256,100)
    threshold = -(k0+Q(3,100))/rp
    euler = threshold+Q(27,2000)*k0/rp
    assert 0 < euler < 1 < threshold and Q(3,5)<euler
    return {
        "sha256": DIGEST, "cells": len(raw),
        "raw_piecewise": {k:outward(v) for k,v in before.items()},
        "raw_defects": counterexamples(orig),
        "raw_cuda_start_fp32_drive": counterexamples(orig,True),
        "stitched": {k:outward(v) for k,v in bounds.items()},
        "rest": {k:outward((z,z)) for k,z in zip(
            ("r0","K0","rp","rho_implicit","rho_euler"),(r0,k0,rp,threshold,euler))}}


if __name__=="__main__":
    print(json.dumps(certificate(), indent=2))
