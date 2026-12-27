"""Exact scalar price ceilings for the fixed delayed ridge response."""
from fractions import Fraction as F
from ..direct_cancel_online.blend import clip,objective,optimum
from ..direct_repeated.study import check


PRICES = tuple(map(F,("0","1/10000","1/1000","1/100","1/20")))


def value(C,G,c,g,x):
    z = clip((x+g)/(1+c))
    a,b = sorted((x,z))
    y = max(a,min(b,optimum(C,G)))
    return objective(C,G,x)-objective(C,G,y)


def envelope(C,G,c,g):
    if C==0 or c==0:
        return F(0)
    opt = optimum(C,G)
    points = (F(0),F(1),-g,1+c-g,g/c,opt,(1+c)*opt-g)
    cap = max(value(C,G,c,g,z) for z in points if 0<=z<=1)
    check(cap>=0,"relaxed state")
    return cap


def ceilings(rows):
    C = G = F(0)
    terms = []
    for c,g,count in reversed(rows):
        cap = envelope(C,G,c,g)
        terms.append((C,G,cap))
        C += c
        G += g
    return list(reversed(terms))


def first_terms(rows,terms,h):
    return [objective(C,G,h)-objective(C,G,clip((h+g)/(1+c)))
            for (c,g,count),(C,G,cap) in zip(rows,terms,strict=True)]


def replay(rows,terms,h,selected):
    C = G = spent = gain = direct = F(0)
    for i,((c,g,count),(Cs,Gs,cap)) in enumerate(zip(rows,terms,strict=True)):
        x = clip((h+G)/(1+C))
        direct += objective(c,g,h)-objective(c,g,x)
        if i in selected:
            C += c
            G += g
            spent += count
            y = clip((h+G)/(1+C))
            lift = objective(Cs,Gs,x)-objective(Cs,Gs,y)
            check(lift<=cap,"suffix dominance")
            gain += lift
    check(gain==direct,"accounting identity")
    return gain,spent


def bound(rows,terms,h,p):
    first = first_terms(rows,terms,h)
    future = guarded = single = F(0)
    for i in reversed(range(len(rows))):
        fee = rows[i][2]*p
        net = first[i]-fee
        single = max(single,net)
        guarded = max(guarded,net+future)
        future += max(F(0),terms[i][2]-fee)
    unrestricted = sum((objective(c,g,h)-objective(c,g,optimum(c,g)) for c,g,count in rows),F(0))
    high = min(guarded,unrestricted)
    check(0<=single<=high<=future,"bounds")
    return dict(single=single,upper=high,relaxed=future,free_ceiling=unrestricted)
