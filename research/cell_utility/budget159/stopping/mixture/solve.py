"""Extreme points of one mean half-space. Never interpolate the two reported CVaRs."""
from fractions import Fraction as F
from ...reproduce import require
from ...dominance.bounds import gates
from .pool import mix

BITS = 64


def crossings(parent,a,b):
    # a is the high mean vertex, b the low mean. t is the probability on b.
    floor,ceiling = parent["mean"]
    al,ah = a["mean"]
    bl,bh = b["mean"]
    require(bl<=bh<floor<=ceiling<al<=ah,"strict opposite signs")
    return (al-ceiling)/(al-bl),(ah-floor)/(ah-bh)


def grid(t,bits=BITS,up=False):
    denominator = 1<<bits
    n,rem = divmod(t.numerator*denominator,t.denominator)
    return F(n+int(up and rem!=0),denominator)


def random_bits(t):
    require(0<=t<=1 and t.denominator&(t.denominator-1)==0,"binary sampling")
    return t.denominator.bit_length()-1


def affordable(t,draw):
    require(type(draw) is int and 0<=draw<1<<random_bits(t),"unsigned uniform draw")
    return draw<t.numerator


def solution(states,boxes,prune=True):
    parent = boxes[0]
    high,low,equal = [],[],[0]
    for k,row in boxes.items():
        if not k:
            continue
        a,b = row["mean"]
        l,h = parent["mean"]
        if a>h:
            high.append(k)
        elif b<l:
            low.append(k)
        else:
            require(a==b==l==h,"indeterminate mean")
            equal.append(k)
    singles = high+equal
    best_key = max(singles,key=lambda k:(boxes[k]["J"][0],-k))
    upper = max(boxes[k]["J"][1] for k in singles)
    best = (best_key,best_key,F(0),boxes[best_key])
    feasible = (0,0,F(0),parent)
    for k in singles:
        if all(gates(parent,boxes[k]).values()) and boxes[k]["J"][0]>feasible[-1]["J"][0]:
            feasible = k,k,F(0),boxes[k]
    strict_key = feasible[0]
    total = skipped = 0
    strongest = None
    for a in high:
        for b in low:
            total += 1
            x,y = boxes[a],boxes[b]
            left,right = crossings(parent,x,y)
            def bound(t):
                return x["J"][1]*(1-t)+y["J"][1]*t
            chord = max(bound(left),bound(right))
            if prune and chord<=feasible[-1]["J"][0]:
                skipped += 1
                continue
            t,u = grid(left),grid(right,up=True)
            lower = mix(states[a],states[b],t)
            higher = mix(states[a],states[b],u)
            require(lower["mean"][0]>=parent["mean"][1],"infeasible lower endpoint")
            limit = min(chord,max(lower["J"][1],higher["J"][1]))
            upper = max(upper,limit)
            if strongest is None or limit>strongest[-1]:
                strongest = (a,b,left,right,limit)
            if lower["J"][0]>best[-1]["J"][0]:
                best = a,b,t,lower
            if all(gates(parent,lower).values()) and lower["J"][0]>feasible[-1]["J"][0]:
                feasible = a,b,t,lower
    require(upper>=best[-1]["J"][0]>=feasible[-1]["J"][0],"bounds")
    return dict(high=len(high),low=len(low),equal=len(equal),crossings=total,pruned=skipped,
                pure=best_key,pure_strict=strict_key,upper=upper,strongest=strongest,
                relaxed=best,strict=feasible)
