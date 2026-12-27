"""Rational prefix reachability and suffix contribution bounds."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_online.blend import clip,optimum
from ..direct_cancel_suffix.envelope import value


def direction(history,h,side):
    # v tracks the numerator in the selected orientation.
    ordered = sorted(((side*g/c,c,side*g) for c,g,n in history if c),reverse=True)
    H,v = F(1),side*h
    points = [(H,v)]
    for ratio,c,g in ordered:
        if ratio*H<=v:
            break
        H,v = H+c,v+g
        points.append((H,v))
        if v>=H*(1 if side==1 else 0):
            break
    return points


def threshold(points,level):
    if level<=points[0][1]:
        return F(1)
    H,v = points[0]
    for W,y in points[1:]:
        if y>=level*W:
            # Add the fractional part of this step needed for the boundary.
            share = (level*H-v)/((y-v)-level*(W-H))
            check(0<share<=1,"fraction")
            return H+share*(W-H)
        H,v = W,y
    raise ValueError("unreachable boundary")


def restricted(C,G,c,g,left,right,H):
    if C==0 or c==0:
        return F(0)
    check(0<=left<=right<=1 and H>=1,"domain")
    a,b = c/H,g/H
    s = optimum(C,G)
    points = (left,right,-b,1+a-b,b/a,s,(1+a)*s-b)
    maximum = max(value(C,G,a,b,x) for x in points if left<=x<=right)
    check(maximum>=0,"contribution")
    return maximum


def available(history,h,C,G,c,g,steps):
    check(steps>=1,"partition")
    whole = sharp = F(0)
    ends = []
    for side in (-1,1):
        points = direction(history,h,side)
        W,y = points[-1]
        final = clip(side*y/W)
        ends.append(final)
        whole = max(whole,restricted(C,G,c,g,min(h,final),max(h,final),F(1)))
        if final==h:
            sharp = max(sharp,restricted(C,G,c,g,h,h,F(1)))
            continue
        for j in range(steps):
            x = h+(final-h)*j/steps
            z = h+(final-h)*(j+1)/steps
            limit = threshold(points,side*x)
            sharp = max(sharp,restricted(C,G,c,g,min(x,z),max(x,z),limit))
    check(sharp<=whole,"nested state relaxation")
    return whole,sharp,ends


def tighten(rows,terms,h,steps=4):
    weight_only,weighted,details = [],[],[]
    for i,((c,g,n),(C,G,cap)) in enumerate(zip(rows,terms,strict=True)):
        if cap:
            first,second,ends = available(rows[:i],h,C,G,c,g,steps)
            check(second<=first<=cap,"prefix bound")
            details.append((first<cap,second<first,second==0))
        else:
            first = second = F(0)
        weight_only.append((C,G,first))
        weighted.append((C,G,second))
    return weight_only,weighted,details
