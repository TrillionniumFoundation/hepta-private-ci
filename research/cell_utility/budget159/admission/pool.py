"""Exact per-world mixtures of order and outcome. The CVaR of the mixture is taken last."""
from collections import Counter
from fractions import Fraction as F
from .orders import KINDS,N,COUNT
from ..dominance.bounds import bounds,gates,interval,resampled
from ..reproduce import require
import numpy as np


def mix(counts,law):
    require(sum(counts.values())==COUNT and min(counts.values())>0,"order mixture")
    if len(counts)==1:
        return law[next(iter(counts))]
    payoff,calls = Counter(),F()
    for x,n in counts.items():
        q = F(n,COUNT)
        calls += q*law[x]["calls"]
        for k,p in law[x]["payoff"].items():
            payoff[k] += p*q
    require(sum(payoff.values())==1,"pool")
    return dict(payoff=payoff,calls=calls,mean=sum(k*p for k,p in payoff.items()))


class Pool:
    def __init__(self,summary):
        self.summary = summary
        self.rows = {k:[[] for _ in range(N+1)] for k in KINDS}
        self.counts = {k:[Counter() for _ in range(N+1)] for k in KINDS}

    def add(self,policies,pmfs):
        scores = {}
        def evaluate(x):
            if x not in scores:
                p = pmfs[x]
                scores[x] = self.summary.metrics(p["payoff"],p["calls"],F(1))
            return scores[x]
        cache = {}
        for k,(curves,events) in policies.items():
            for t,counts in enumerate(curves):
                key = frozenset(counts.items())
                if key not in cache:
                    cache[key] = mix(counts,pmfs)
                self.rows[k][t].append(cache[key])
                row = self.counts[k][t]
                row["multiple"] += int(len(counts)>1)
                row["disagreement"] += COUNT**2-sum(n*n for n in counts.values())
                if not t:
                    continue
                for (x,y),n in events[t-1].items():
                    a,b = evaluate(x),evaluate(y)
                    row["changed"] += n
                    row["J_up"] += n*int(b["J"]>a["J"])
                    row["J_down"] += n*int(b["J"]<a["J"])
                    row["mean_down"] += n*int(b["mean"]<a["mean"])
                    row["calls_up"] += n*int(b["calls"]>a["calls"])

    def tables(self):
        boxes,paths = {},{}
        cache = {}
        for k,curve in self.rows.items():
            prev = None
            paths[k] = []
            for t,items in enumerate(curve):
                identity = tuple(map(id,items))
                if identity not in cache:
                    cache[identity] = bounds(items,self.summary)
                box = cache[identity]
                row = self.counts[k][t]
                info = {u:row[u]/(len(items)*COUNT) for u in
                        ("changed","J_up","J_down","mean_down","calls_up")}
                shift = {} if prev is None else {
                    u:[float(a-prev[u][1]),float(b-prev[u][0])] for u,(a,b) in box.items()}
                paths[k].append(dict(values=interval(box,self.summary),shift=shift,
                     multiple=row["multiple"],probability=info,
                     different_orders=row["disagreement"]/(len(items)*COUNT**2)))
                prev = box
            boxes[k] = prev
        return boxes,paths

    def report(self,bootstrap=True):
        boxes,paths = self.tables()
        if not bootstrap:
            return paths
        rng = np.random.default_rng(620420261226)
        ref = ("replace","single")
        delta = {k:[] for k in ref}
        n = len(self.rows["joint"][-1])
        for _ in range(40):
            m = rng.multinomial(n,np.full(n,1/n),size=100)/n
            scores = {k:resampled(self.rows[k][-1],m)["J"] for k in ("joint",*ref)}
            for k in ref:
                delta[k].extend(scores["joint"]-scores[k])
        tests = {}
        for k in ref:
            condition = gates(boxes[k],boxes["joint"])
            ci = np.quantile(delta[k],[.025/4,1-.025/4]).tolist()
            tests[k] = dict(checks=condition,paired=ci,passed=all(condition.values()) and ci[0]>0)
        return dict(paths=paths,comparisons=tests)
