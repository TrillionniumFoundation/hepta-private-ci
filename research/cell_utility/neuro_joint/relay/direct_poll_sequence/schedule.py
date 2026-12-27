"""Exact duration, decision fees and precommitted two-table schedules."""
from fractions import Fraction as F
from functools import lru_cache
from struct import pack,unpack
from ..direct_repeated.study import check


@lru_cache(None)
def power(x,n):
    return x**n


def risk(x,y,n,small):
    return power(x,small)*power(y,n-small)


def largest(x,y,alpha,n):
    # x is the low-power probe's probability of accepting at the boundary.
    check(0<y<x<1 and 0<alpha<1 and n>0,"domain")
    if power(y,n)>alpha:
        return None
    lo,hi = 0,n+1
    while lo+1<hi:
        a = (lo+hi)//2
        if risk(x,y,n,a)<=alpha:
            lo = a
        else:
            hi = a
    base = risk(x,y,n,lo)
    if lo==n:
        return lo,F(0)
    higher = risk(x,y,n,lo+1)
    check(base<=alpha<higher,"integer boundary")
    w = (alpha-base)/(higher-base)
    check((1-w)*base+w*higher==alpha,"randomized boundary")
    return lo,w


def amounts(x,y,alpha,n,randomized):
    result = largest(x,y,alpha,n)
    if result is None:
        return None
    k,w = result
    return k+(w if randomized else F(0))


def variants(n,mean):
    lower = int(mean)
    weights = [(lower,1-(mean-lower))]
    if lower<mean:
        weights.append((lower+1,mean-lower))
    result = []
    for a,w in weights:
        payload = pack(">HH",a,n-a)
        check(unpack(">HH",payload)==(a,n-a),"counts")
        result.append(dict(weak=a,strong=n-a,prob=w,metadata=len(payload)))
    return result


def search(params,alpha,randomized,transfer,cap=65535):
    p = params
    cost = p["price"]*transfer
    x,y = p["pass"]
    previous = None
    for n in range(1,cap+1):
        a = amounts(x,y,alpha,n,randomized)
        if a is None:
            continue
        z = n-a
        utility = p["win"]*a+p["strong"]*z-cost
        if utility<=0:
            previous = dict(n=n,mean=a,net=utility)
            continue
        options = variants(n,a)
        chance = sum(v["prob"]*risk(x,y,n,v["weak"]) for v in options)
        check(chance<=alpha and a>0,"risk and paid activation")
        intercept = p["bad"]*a+p["strong"]*z-cost
        slope = (p["win"]-p["bad"])*a
        root = -intercept/slope
        boundary = intercept+p["threshold"]*slope
        check(root<1 and boundary<=0 and slope+intercept==utility,"break-even")
        spent = a*p["low_cost"]+z*p["high_cost"]+cost
        return dict(n=n,mean=a,shared=utility,boundary=boundary,threshold=root,spent=spent,
                    local=n*p["local_cost"],reserve=n*p["cap"]+cost,pass_rate=chance,
                    options=options,previous=previous,transfer=transfer)
    raise ValueError("duration cap")


def inputs(trade,probe):
    low = probe["records"]["policy/0"]
    high = probe["records"]["local"]
    controls = []
    for field in ("log","bill"):
        table = trade[field]
        check(len(table["lookup"])==32 and None not in table["lookup"],"all masks")
        for mask,k in enumerate(table["lookup"]):
            option = table["options"][k]
            if mask&1:
                check(F(option["gain"][0])==-5 and option["detected"]==31,"strong ceiling")
            else:
                check(F(option["gain"][0])==7 and option["detected"]==30,"weak ceiling")
        for ref in (low,high):
            controls.append(ref["observation"][field]["worst"])
    check(controls==["748/755","741/755"]*2,"matching risks")
    check(list(map(F,low["net"]))==[7,-144,-144,-144,-144] and
          list(map(F,high["net"]))==[-5]*5,"fixed payoff vectors")
    check(probe["price"]==5 and F(probe["threshold"])==F(144,151),"break-even")
    def gross(row):
        return 5*(F(row["wire"])+F(row["rounds"]))
    return dict(win=F(7),bad=F(-144),strong=F(-5),price=5,threshold=F(144,151),
                low_cost=gross(low),high_cost=gross(high),local_cost=gross(high)-5,
                cap=5*max(low["maximum"],high["maximum"]),**{"pass":tuple(map(F,controls[:2]))})


def study(trade,probe,reverse):
    params = inputs(trade,probe)
    size = trade["log"]["options"][trade["log"]["best"][0]]["table"]["size"]
    check(size==138,"weak policy bytes")
    reports = {}
    configs = [(alpha,rand,fee) for alpha in map(F,probe["risks"]) for rand in (False,True)
               for fee in (0,4,4+size)]
    for alpha,rand,fee in (configs[::-1] if reverse else configs):
        item = search(params,alpha,rand,fee)
        reports[f"{alpha}/{int(rand)}/{fee}"] = item
    return dict(params=params,scenarios=reports)
