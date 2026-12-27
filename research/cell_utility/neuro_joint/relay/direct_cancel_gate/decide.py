"""Compare second-status decisions after identical first calls."""
from fractions import Fraction as F
from functools import lru_cache
from random import Random
from ..direct_repeated.study import check
from ..direct_cancel_guard.guard import feasible
from ..direct_cancel_coin.policy import best
from ..direct_cancel_dual.solve import solve
from ..direct_cancel_value.value import gains,posterior
from .gate import B,test,policy,floor,rounding,packed


RULES = ("stop","path","gate","quantized","grid","dual","model")
EXTRAS = ("0","1/100")


def first(base,legs,price):
    values = gains(base,legs)
    i = values.index(max(values))
    return i if values[i]>price else None


@lru_cache(maxsize=8192)
def certify(prior,base,r,p):
    buy,d = test(prior,base,r,p)
    rounded = rounding(prior)
    up = p+F(1,B)
    raw,_ = test(rounded,base,r,p)
    guarded,g = test(rounded,base,r,up)
    m1,m2 = packed(rounded,base,r,p),packed(rounded,base,r,up)
    act = policy(prior,base,r,d)
    native = policy(rounded,base,r,g)
    oracle = solve(prior,base,r)
    optimal = oracle["policy"]
    gross = oracle["lower"]
    grid = optimal if r==1 else policy(prior,base,r,best(prior,feasible(base,r,()),r)[1])
    controls = {"gate":act,"quantized":native,"grid":grid,"dual":optimal,"path":act}
    base_gross = {k:floor(prior,base,r,v) for k,v in controls.items()}
    check((base_gross["gate"]>p)==buy,"threshold")
    check(gross==base_gross["dual"] and oracle["control"]==base_gross["grid"],"bounds")
    check(max(base_gross.values())<=oracle["upper"],"upper")
    check(not guarded or base_gross["quantized"]>p,"quantized protection")
    check(not base_gross["grid"]>p or buy,"shift completeness")
    use = {k:base_gross[k]>p for k in controls}
    use["quantized"] = guarded
    use["path"] &= r==1
    flags = dict(raw_change=int(raw!=buy),guard_change=int(guarded!=buy),
                 dual_undecided=int(gross<=p<oracle["upper"]),
                 strict_extra=int(not buy and gross>p))
    return controls,base_gross,use,flags,((m1,raw),(m2,guarded))


def offer(base,legs,idx,status,p,pos,lib,cases):
    remain = tuple(i for i in range(len(legs)) if i!=idx)
    rest = tuple(legs[i] for i in remain)
    current = posterior(base,rest,status if idx is not None else 1)
    stop = None,None,current,F(0)
    plans = {name:stop for name in RULES}
    if idx is None or status==0 or not rest:
        return current,{},plans
    flag = base or status==2
    r = len(rest)
    check(posterior(flag,rest,1)==current,"posterior")
    controls,values,use,stats,calls = certify(current,flag,r,p)
    for args,accept in calls:
        check(lib.check_gate(*args)==int(accept),"native parity")
        cases.append((args,accept,current,flag,r,p if args==calls[0][0] else p+F(1,B)))
    picked = remain[Random(24512837+pos).randrange(r)]
    for name,accept in use.items():
        if accept:
            plans[name] = picked,controls[name],current,values[name]-p
    j = first(flag,rest,p)
    if j is not None:
        others = rest[:j]+rest[j+1:]
        action = tuple(posterior(flag,others,z) for z in range(3))
        plans["model"] = remain[j],action,current,None
    info = dict(stats,chances=1,single=int(r==1),cap=values["dual"])
    return current,info,plans
