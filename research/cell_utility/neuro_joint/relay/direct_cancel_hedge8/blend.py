"""Convex interpolation of two count forecasts using only integer operations."""
from fractions import Fraction as F
from functools import lru_cache
from ..direct_repeated.study import check
from ..direct_cancel_shift8.rows import quantize,add,Q
from ..direct_cancel_prior_clock8.schedule import PRIMARY,A,benefit,SCALE


MODES = ("pool","half","exact","robust")


def extreme(m):
    check(0<=m<=7*PRIMARY,"remote")
    a,r = divmod(m,PRIMARY)
    return a*PRIMARY**2+r*r


def weight(mode,t,m,u):
    check(0<=t<=PRIMARY and 0<=m<=7*PRIMARY and mode in MODES,"selection")
    if m==0:
        return 0,1
    if mode=="pool":
        return 1,1
    if mode=="half":
        return 1,2
    T = A+t
    if mode=="robust":
        u = extreme(m)
    check(m<=u<=extreme(m),"second moment")
    num = A*m*(T+m)
    den = T*(2*A*m+m*m+u)
    check(0<num<den,"interior")
    return num,den


@lru_cache(32768)
def reports(prior,own,remote,u):
    # u may affect only the exact statistic.
    t,m = sum(own),sum(remote)
    check(sum(prior)==A and min(own+remote+prior)>=0,"counts")
    x = add(prior,own)
    y = add(x,remote)
    a = sum(x)
    b = sum(y)
    table = []
    for mode in MODES:
        p,q = weight(mode,t,m,u if mode=="exact" else None)
        numerators = tuple((q-p)*b*i+p*a*j for i,j in zip(x,y,strict=True))
        check(sum(numerators)==q*a*b and q*a*b*Q<1<<63,"integer size")
        table.append(quantize(numerators))
    return tuple(table)


@lru_cache(None)
def gains(first,t,m,u):
    G,H = benefit(first,t,m,u)
    beta = F(*weight("exact",t,m,u))
    out = []
    for mode in MODES:
        b = F(*weight(mode,t,m,u if mode=="exact" else None))
        common = b*(2-b)*G/SCALE
        harm = b*b*H/SCALE
        check((G*beta-(common-harm)*SCALE)==(G+H)*(beta-b)**2,"regret")
        out.append((common,harm))
    return tuple(out)
