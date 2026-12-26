from collections import Counter
from prefix import root
from ..direct_queue.replay import calendar,ZERO,LAGS
from ..direct_repeated.study import check
from ..direct_lag_range.sweep import HOUR
from .policy import BUDGETS,OPTIONS
from .learn import selected,choices,fee,row,PRICES


def token(key):
    return "/".join(map(str,key))


def snapshot(traces,loss,fit,reverse):
    records = []
    for t in [*traces,loss]:
        offers = sorted((budget,mode,k,*t.choose(budget,mode,k))
                        for mode,k in choices(reverse) for budget in BUDGETS)
        records.append((t.high,t.path,root(offers)))
    keys = selected(fit)
    return dict(intervals=len(traces),paths=root(records),keys=keys,
                selected=root([[t.choose(*key) for key in keys] for t in [*traces,loss]]))


def analyze(tasks,traces,loss,fit,reverse):
    dates = calendar(tasks,ZERO)
    cache = {}
    keys = selected(fit)
    decisions = {key:[] for key in keys}
    grid = [(-1 if lag is None else next(i for i,t in enumerate(traces) if t.high>=lag*1000000))
            for lag in LAGS]
    weights = [t.high-(traces[i-1].high if i else 0) for i,t in enumerate(traces)]
    check(sum(weights)==HOUR,"full range")
    best = {(budget,price):[] for budget in BUDGETS for price in PRICES}
    for t in [*traces,loss]:
        for budget in BUDGETS:
            results = {}
            for mode,k in choices(reverse):
                option = t.choose(budget,mode,k)
                if option not in results:
                    results[option] = row(tasks,dates,t,option,cache)
                key = budget,mode,k
                if key in decisions:
                    decisions[key].append((results[option],option[-1]))
            for price in PRICES:
                best[budget,price].append(max(fee(r,price) for r in results.values()))

    def costmap(vals,price):
        return [fee(item,price) for item,why in vals]

    def total(v):
        return sum(v[i] for i in grid)

    def changes(u,v):
        delta = [a-b for a,b in zip(u,v,strict=True)]
        least,greatest = min(delta[:-1]),max(delta[:-1])
        areas = [0]*3
        for d,w in zip(delta[:-1],weights,strict=True):
            areas[(d>0)-(d<0)+1] += w
        index = delta.index(least)
        return dict(grid=[delta[i] for i in grid],sum_grid=total(delta),min=least,max=greatest,width=areas,
                    first_min=[traces[index-1].high if index else None,traces[index].high])

    records = {}
    for key,values in decisions.items():
        reasons = Counter()
        for j,(_,why) in enumerate(values[:-1]):
            reasons[why] += weights[j]
        records[token(key)] = dict(grid=[values[i] for i in grid],stops=dict(reasons),
                                   ranges=[[min(x),max(x)] for x in zip(*(r for r,w in values),strict=True)])
    reports = {}
    for name,r in fit["policies"].items():
        role,budget,label,mode = name.split("/")
        p = int(label)
        k = r["k"]
        fixed = fit["policies"][f"{role}/{budget}/{p}/fixed"]["k"]
        val = costmap(decisions[budget,mode,k],p)
        trained = costmap(decisions[budget,"fixed",fixed],p)
        none = costmap(decisions[budget,"fixed",0],p)
        full = costmap(decisions[budget,"fixed",68],p)
        reports[name] = dict(k=k,net=total(val),fixed=changes(val,trained),zero=changes(val,none),
                             full=changes(val,full),oracle=changes(best[budget,p],val))
    return dict(lags=list(LAGS),plans=records,reports=reports)
