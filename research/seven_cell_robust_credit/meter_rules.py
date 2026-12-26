"""Twelve actions fitted only on A. Costs and choices use integer arithmetic."""
from collections import defaultdict
from meter_source import check

ARM_COUNT = 12
ANCHOR = 5
NONE = 1000001
RULE_COUNT = 8


def summaries(rows,p):
    gains = defaultdict(int)
    exposure = error = peak = 0
    for _,x,y in rows:
        d = abs(x-y)
        gains[x] += p-d
        exposure += x+p
        error += d
        peak = max(peak,d)
    order = sorted(gains)
    check(order and exposure>0,"missing clock group")
    last = left = lowest = 0
    interval = (0,0,0)
    threshold = (0,-1)
    for n,x in enumerate(order,1):
        last += gains[x]
        threshold = max(threshold,(last,x))
        interval = max(interval,(last-lowest,-left,-n))
        if last<lowest:
            lowest,left = last,n
    gain,begin,end = interval
    lo,hi = (order[-begin],order[-end-1]) if gain else (1,0)
    return dict(lo=lo,hi=hi,cut=threshold[1],avg=int(error>p*len(rows)),
                total=exposure,d=error,m=peak)


def fit(rows):
    check(len(rows)==112,"A length")
    p = max(1,sum(x for _,x,_ in rows)//(10*len(rows)))
    return dict(p=p,shared=summaries(rows,p),
                groups=[summaries([r for r in rows if r[0]==j],p) for j in range(8)])


def outputs(model,slot,x):
    p = model["p"]
    bits = [1,0]
    for k in (model["shared"],model["groups"][slot]):
        bits.append([int(not k["lo"]<=x<=k["hi"]),int(x>k["cut"]),k["avg"],
                     int((x+p)*k["d"]>p*k["total"]),
                     int((x+p)*(k["d"]-k["m"])>p*k["total"])])
    return bits[:2]+[act for pair in zip(*bits[2:],strict=True) for act in pair]


def selection(fn,v,incumbent,options,values,history,count):
    check(v in range(8) and incumbent in options,"owner")
    ranks = []
    for k in options:
        losses = values[k]
        n = len(losses)
        lookback = bool((v&4) and count)
        mean = history[k]//count if lookback else NONE
        penalize = int((v&2)!=0 and k!=incumbent)
        args = [n,sum(losses),max(losses),v&1,mean,penalize]
        value = fn(*args)
        check(value!=2**64-1,"rank input")
        ranks.append((value,int(k!=incumbent),k))
    return min(ranks)[2]


def offspring(v):
    return [v,v^1,v^2,v^4]


def initial():
    return dict(owner=0,completed=0,arms=[0]*ARM_COUNT,rules=[0]*RULE_COUNT,
                count=0,previous=[0]*RULE_COUNT)


def fixed_rulers(state):
    def best(name):
        return min(range(RULE_COUNT),key=lambda k:(state[name][k],k))
    return dict(inherited=state["owner"],follow=best("rules"),last=best("previous"))
