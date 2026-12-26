"""Rebuild the original exact gain digest and solve the training-only menu problem."""
from fractions import Fraction as F
from hashlib import sha256
from time import process_time_ns
from ...coalition.family import Family,route
from ...dominance.replay import models
from ...reproduce import read,require
from ...shared.train import parse,save
from ..train import HERE,build,source
from ..select import send,value
from .search import optimum


def run(a,assets):
    saved = read(HERE,"train.json")
    require(saved["source"]==source(),"historical program")
    ctx,_,law,_,model,_,_,impl,worlds = assets
    clock = {}
    actors,ids = build(a,assets,clock)
    require(ids==saved["models"],"original archives")
    family = Family(ctx,actors)
    digest = sha256()
    rows = []
    for p in worlds:
        final,pmf = route(ctx,law,model,p,family.trees(p))
        values = {}
        for x in set(final):
            v = pmf[x]
            values[x] = impl.w.summary.metrics(v["payoff"],v["calls"],F(1))["J"]
        row = [F(values[q]-values[final[0]]) for q in final[1:]]
        for q in row:
            digest.update(send(q))
        rows.append(row)
    require(digest.hexdigest()==saved["gains"],"training gains")
    upper = value(rows,range(32))
    best = F(0)
    found = None
    curve = []
    runtime = []
    for k in range(1,9):
        t = process_time_ns()
        support,q,proof = optimum(rows,k)
        runtime.append(process_time_ns()-t)
        greedy = value(rows,saved["groups"]["marginal"][:k])
        require(best<=q<=upper and greedy<=q,"comparison")
        best = q
        if found is None and q*20>=19*upper:
            found = k
        curve.append(dict(k=k,ids=support,optimal=float(q),greedy=float(greedy),gap=float(q-greedy),
                          fraction=float(q/upper),equal=q==greedy,certificate=proof))
        print("slots",k,curve[-1]["optimal"],curve[-1]["fraction"],proof["counts"]["visited"],flush=True)
    return dict(gains=digest.hexdigest(),upper=float(upper),first95=found,curve=curve,
                environments=len(rows),held_environments=0),dict(cpu_ns=runtime)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        result,clock = run(a,assets)
        save(a.out,"results.json",result)
        save(a.out,"time.json",clock)
