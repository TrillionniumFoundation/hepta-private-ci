from collections import defaultdict
from prefix import root
from ..direct_queue.replay import calendar,ZERO,LAGS
from ..direct_lag_range.sweep import clocks
from ..direct_lag_range.metrics import value
from ..direct_repeated.study import check
from .policy import OPTIONS,BUDGETS,ANCHOR,one


PRICES = (0,1,5)
ROLES = ("pooled","even","odd")
NAMES = ("solved","switches","bytes","rounds","overrides")


def choices(reverse):
    modes = list(OPTIONS)
    for mode in modes[::-1] if reverse else modes:
        for k in OPTIONS[mode][::-1] if reverse else OPTIONS[mode]:
            yield mode,k


def fee(row,price):
    solved,switches,wire,rounds,overrides = row
    return 1000*solved-100*switches-price*(wire+rounds)


def row(tasks,dates,trace,offer,cache):
    n,wire,rounds,used,why = offer
    path = trace.route(n)
    if path not in cache:
        v = value(tasks,dates,path,ANCHOR)
        cache[path] = (v["solved"],v["switches"])
    check(used==sum(i!=ANCHOR for i in path),"override count")
    return (*cache[path],wire,rounds,used)


def training(tasks,prior,reverse):
    check(len(tasks)==33 and prior[ANCHOR]==max(prior),"airline fit")
    keys = sorted(tasks)
    summary = {}
    groups = {}
    for idx in ((1,0) if reverse else (0,1)):
        panel = {k:tasks[k] for k in keys[idx::2]}
        dates = calendar(panel,ZERO)
        times = clocks(dates)
        work = {}
        cache = {}
        stages = []
        for lag in LAGS:
            trace = one(panel,times,prior,None if lag is None else lag*1000000)
            stages.append(trace.path)
            for mode,k in choices(reverse):
                for quota in BUDGETS:
                    offer = trace.choose(quota,mode,k)
                    values = row(panel,dates,trace,offer,cache)
                    work.setdefault((quota,mode,k),[]).append(values)
        name = "odd" if idx else "even"
        groups[name] = {key:tuple(map(sum,zip(*v,strict=True))) for key,v in work.items()}
        summary[name] = dict(tasks=len(panel),panel=root(sorted(panel)),
                             paths=root(stages),scores=root(sorted(work.items())))
    groups["pooled"] = {key:tuple(a+b for a,b in zip(groups["even"][key],groups["odd"][key],strict=True))
                        for key in groups["even"]}
    policies = {}
    for role,tab in groups.items():
        for budget in BUDGETS:
            for price in PRICES:
                for mode,options in OPTIONS.items():
                    def rank(k):
                        r = tab[budget,mode,k]
                        return -fee(r,price),r[2]+r[3],r[4],options.index(k)
                    k = min(options,key=rank)
                    candidate = tab[budget,mode,k]
                    result = dict(k=k,aggregate=candidate,net_milli=fee(candidate,price),
                                  distinct_totals=len({tab[budget,mode,i] for i in options}))
                    policies[f"{role}/{budget}/{price}/{mode}"] = result
    return dict(summary=summary,columns=NAMES,policies=policies)


def selected(fit):
    keep = {(budget,"fixed",m) for budget in BUDGETS for m in (0,68)}
    for name,entry in fit["policies"].items():
        role,budget,price,mode = name.split("/")
        keep.add((budget,mode,entry["k"]))
    return sorted(keep)
