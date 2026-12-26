"""Forecast from a single provider's own completed dates, in exact integer arithmetic."""
from math import lcm
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import digest,check

RULES = ("gate","complete","maximum","last","mean","half_step","normalized")
TRAINED = RULES[2:]
UNIT = lcm(1<<12,*range(1,13))


def update(rule,prev,y):
    n,s = prev
    if rule=="mean":
        v = s+y
    elif rule=="normalized":
        # w' = w-(w-y)/(n+1). The old denominator is n when n > 0.
        if n:
            gradient_numerator = s-n*y
            new_numerator = (n+1)*s-gradient_numerator
            v,residue = divmod(new_numerator,n)
            check(residue==0,"exact gradient step")
        else:
            v = y
    elif rule=="half_step":
        gradient_numerator = s-(y<<n)
        v = 2*s-gradient_numerator
    elif rule=="last":
        v = y
    else:
        check(rule=="maximum","rule")
        v = max(s,y)
    check(0 <= n < 12 and 0 <= y < (1<<32)-1 and 0 <= v < (1<<64),"fit")
    return n+1,v


def forecast(rule,state):
    n,v = state
    if not n:
        return 0,1
    if rule in ("mean","normalized"):
        return v,n
    if rule=="half_step":
        return v,1<<n
    return v,1


def fit(rule,days,clocks):
    check(rule in TRAINED and len(days)==12,"observations")
    memory = [{} for _ in range(8)]
    predictions = []
    cold,repeat = [0,0],[0,0]
    event_counts = []
    times = clocks.setdefault(rule,{"predict":[],"update":[],"error":[]})
    for _,targets in days:
        t = tick()
        prior = [{k:forecast(rule,state) for k,state in bank.items()} for bank in memory]
        predictions.append(prior)
        times["predict"].append(elapsed(t))
        t = tick()
        for row,p in zip(targets,prior,strict=True):
            for k,y in row.items():
                a,b = p.get(k,(0,1))
                track = repeat if k in p else cold
                check(UNIT%b==0,"loss denominator")
                track[0] += 1
                track[1] += ((a-b*y)*(UNIT//b))**2
        times["error"].append(elapsed(t))
        event_counts.append(sum(map(len,targets)))
        t = tick()
        for row,bank in zip(targets,memory,strict=True):
            for k,y in row.items():
                bank[k] = update(rule,bank.get(k,(0,0)),y)
        times["update"].append(elapsed(t))
    check(cold[0]==sum(map(len,memory)) and cold[0]+repeat[0]==sum(event_counts),"cold plus repeat")
    return predictions,dict(cold=cold,repeat=repeat,closes=event_counts,
                            forecast=digest(predictions),state=digest(memory))


def eligible(rule,x,k,high,prior):
    if rule=="complete" or x < high.get(k,0):
        return True
    a,b = prior.get(k,(0,1))
    return b*x < a


def project(rule,days,predictions):
    frames = {}
    incremental = 0
    for (snapshots,_),forecast_day in zip(days,predictions,strict=True):
        last = [{} for _ in range(8)]
        for t,records in snapshots.items():
            proposed = []
            for i,(price,high) in enumerate(records):
                new = {k:x for k,x in price.items()
                       if x < last[i].get(k,1<<32) and eligible(rule,x,k,high,forecast_day[i])}
                incremental += sum(x >= high.get(k,0) for k,x in new.items())
                last[i].update(new)
                proposed.append(new)
            frames[t] = proposed
    return frames,incremental
