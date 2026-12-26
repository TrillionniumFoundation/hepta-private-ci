from collections import Counter
from fractions import Fraction as F
from prefix import DOMAINS,root
from ..direct_repeated.study import check,serialize,bit
from ..direct_repeated.scoring import price
from ..direct_queue.replay import LAGS
from ..direct_lag_range.sweep import HOUR
from ..direct_lag_range.metrics import merge,value
from .exact import matrix,distribution,quotas,convolve,describe


def prices(tasks,dates,path):
    logged = [tasks[k][i][t] for (_,k,t,_,_),i in zip(dates,path,strict=True)]
    costs = {}
    for field in ("agent_cost","user_cost"):
        values = [price(ep[field]) for ep in logged]
        check(None not in values,"archived costs")
        costs[field] = sum(values)
    return costs


def differences(a,b):
    return a["solved"]-b["solved"],int(10*(a["net"]-b["net"]))


def prepare(tasks,dates,leader,anchor,plans):
    ctrl,rot,policies = plans
    cache = {}
    def score(path):
        if path not in cache:
            row = value(tasks,dates,path,leader)
            row.update(prices(tasks,dates,path))
            row.update(deviations=sum(i!=anchor for i in path),
                       changed=sum(i!=j for i,j in zip(path,ctrl["5"],strict=True)))
            cache[path] = row
        return cache[path]
    controls = {k:score(v) for k,v in ctrl.items()}
    rolls = [score(p) for p in rot]
    dp = distribution(matrix(tasks,dates),anchor,leader)
    entries = {}
    ids = {}
    counts = {}
    for mode,(intervals,missing) in policies.items():
        def select(item,loss):
            high,path,seen = item
            pid = ids.setdefault(path,len(ids))
            counts[pid] = quotas(path,anchor)
            return high,(pid,),dict(request=2*len(path),on_time=2*len(seen),
                                    late=0 if loss else 2*(len(path)-len(seen)),
                                    lost=len(path) if loss else 0,**score(path))
        entries[mode] = ([select(v,False) for v in intervals],select(missing,True))
    return controls,rolls,dp,entries,counts,quotas(ctrl["5"],anchor)


def combine(items):
    a,b = items
    return {k:a[k]+b[k] for k in a}


def summarize(rows,lost,static,base,lookup):
    highs,paths,values = zip(*rows,strict=True)
    lengths = [highs[0]]+[b-a for a,b in zip(highs,highs[1:])]
    check(sum(lengths)==HOUR and min(lengths)>=0,"clock")
    matched = {}
    widths = Counter()
    labels = []
    for row,w in zip(rows+[lost],lengths+[0],strict=True):
        high,path,s = row
        h,q = differences(s,base)
        quotas,dist = lookup(path)
        token = str((quotas,h,q))
        if token not in matched:
            matched[token] = describe(dist,h,q)
        labels.append(token)
        widths[token] += w
    ranges = {k:(min(x[k] for x in values),max(x[k] for x in values)) for k in values[0]}
    grid = {}
    for lag in LAGS:
        idx = -1 if lag is None else next(i for i,v in enumerate(highs) if v>=lag*1000000)
        grid[str(lag)] = dict(summary=(lost if lag is None else rows[idx])[2],match=labels[idx])
    def span(predicate):
        return sum(w for s,w in zip(values,lengths,strict=True) if predicate(s))
    check(lost[2]["changed"]==0,"static path at loss")
    # Keep distinct matched histograms by target, including zero-width cases.
    return dict(intervals=len(rows),distinct_paths=len(set(paths)),ranges=ranges,
                grid=grid,matched=matched,width_by_match=dict(widths),
                differs_us=span(lambda x:x["changed"]>0),
                wins_static_us=span(lambda x:x["net"]>static["net"]),
                ties_static_us=span(lambda x:x["net"]==static["net"]),
                wins_base_us=span(lambda x:x["net"]>base["net"]),
                ties_base_us=span(lambda x:x["net"]==base["net"]),
                extra_price_static=[min(x["user_cost"]+x["agent_cost"]-
                                        static["user_cost"]-static["agent_cost"] for x in values),
                                    max(x["user_cost"]+x["agent_cost"]-
                                        static["user_cost"]-static["agent_cost"] for x in values)],
                root=root(serialize(rows)))


def analyze(work,previous):
    domains = [prepare(*work[d]) for d in DOMAINS]
    a,b = domains
    joint = {}
    def lookup(paths):
        key = tuple(group[4][pid] for group,pid in zip(domains,paths,strict=True))
        if key not in joint:
            joint[key] = convolve(a[2][key[0]],b[2][key[1]])
        return key,joint[key]
    controls = {k:combine([a[0][k],b[0][k]]) for k in a[0]}
    static,base = controls["5"],controls["0"]
    h,q = differences(static,base)
    rolling = Counter(differences(combine([a[0]["0"],v]),base) for v in b[1])
    uniform = convolve(a[2][a[5]],b[2][b[5]])
    out = dict(controls=controls,uniform=describe(uniform,h,q,True),rolling=describe(rolling,h,q,True),
               response={})
    old = previous["panels"]["pooled"]["rows"]
    for mode in ("global","keyed"):
        rows = merge([g[3][mode][0] for g in domains])
        [lost] = merge([[g[3][mode][1]] for g in domains])
        result = out["response"][mode] = summarize(rows,lost,static,base,lookup)
        for lag in LAGS:
            prior = dict(zip(previous["columns"],old[f"{mode}/{lag}/60/no_credit"],strict=True))
            current = result["grid"][str(lag)]["summary"]
            check(all(F(prior[k])==v for k,v in current.items() if k in prior),"grid outcomes")
    return serialize(out)
