"""Online routes over frozen experts with one update per complete target task."""
import json
from math import log
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..reduction.range.codecs import contract
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import TEACHERS,donors,inventory,target_rows
from .lock import HERE,TEACHER,bind
from .mix import K,NAMES,RATES,TOL,Router,counterexample,forecast


ORDERS = ("forward","reverse")


def trial(core,states,controls,tag,x,p,hi):
    start = perf_counter_ns()
    z,q = core.features(x,p,hi)
    split = perf_counter_ns()
    betas = states[tag]
    check(betas.shape==(241,K),"heads")
    f = lambda b:np.clip(q+z@np.ascontiguousarray(b),0.,1.)
    expert = np.column_stack([f(b) for b in betas.T])
    middle = perf_counter_ns()
    other = {name:f(controls[tag+"_"+name+"_beta"]) for name in ("first","second")}
    end = perf_counter_ns()
    return expert,other,dict(features=split-start,experts=middle-split,controls=end-middle)


def play(expert,external,ids,y,order):
    tasks = np.unique(ids)
    check(len(tasks)>=2 and order in ORDERS and len(y)==len(ids)==len(expert),"coverage")
    routers = {k:Router(k) for k in RATES}
    clock = {k:0 for k in RATES}
    runs,midpoint = [],{}
    for i,t in enumerate(tasks if order=="forward" else tasks[::-1]):
        ix = np.flatnonzero(ids==t)
        x = expert[ix]
        pred = {k:v for k,v in zip(NAMES,x.T,strict=True)}
        pred.update({k:v[ix] for k,v in external.items()})
        pred["static_linear"] = x.mean(axis=1)
        pred["static_substitution"] = forecast(x,np.full(K,1./K),"substitution")[0]
        for k,m in routers.items():
            start = perf_counter_ns()
            pred[k] = m.predict(x)
            clock[k] += perf_counter_ns()-start
        # Only complete feedback after every probability for this task is available.
        labels = y[ix]
        for k,m in routers.items():
            start = perf_counter_ns()
            m.feedback(labels)
            clock[k] += perf_counter_ns()-start
        if i+1==len(tasks)//2:
            midpoint = {k:m.weights.copy() for k,m in routers.items()}
        metrics = lambda p:np.array([np.mean((p-labels)**2),np.mean((p>.5)==labels)])
        row = {k:metrics(v) for k,v in pred.items()}
        row["oracle"] = row[min(NAMES,key=lambda name:row[name][0])]
        runs.append(row)
    values = {k:np.stack([u[k] for u in runs]) for k in runs[0]}
    results = {}
    for k,m in routers.items():
        check(m.tasks==len(tasks) and m.pending is None and
              abs(m.cumulative-values[k][:,0].sum())<TOL,"complete replay")
        results[k] = dict(gaps=m.gaps,mid=midpoint[k],final=m.weights.copy(),
                          regret=float((m.cumulative-m.total.min())/len(tasks)))
    return values,results,clock


def summarize(runs):
    values = {k:np.mean([r[k] for r,_ in runs],axis=0) for k in runs[0][0]}
    n = len(values["left"])
    def summarize_values(v):
        return dict(brier=float(v[:,0].mean()),hit=float(v[:,1].mean()),
                    first_half=float(v[:n//2,0].mean()),last_half=float(v[n//2:,0].mean()))
    metrics = {k:summarize_values(v) for k,v in values.items()}
    bounds = {}
    for k,rate in RATES.items():
        records = [r[k] for _,r in runs]
        gap = {name:max(rec["gaps"][name] for rec in records) for name in records[0]["gaps"]}
        weights = {name:np.mean([rec[name] for rec in records],axis=0).tolist()
                   for name in ("mid","final")}
        bound = log(K)/(rate*n)
        regret = {name:metrics[k]["brier"]-metrics[name]["brier"] for name in NAMES}
        worst = max(rec["regret"] for rec in records)
        check(max(gap.values())<TOL and worst<bound+TOL and max(regret.values())<bound+TOL,
              "prefix and final bound")
        bounds[k] = dict(max_residual=gap,weights=weights,bound=bound,regret=regret,
                         worst_seed_vs_best=worst)
    return dict(tasks=n,metrics=metrics,bounds=bounds)


def gates(panels):
    result = {}
    for order in ORDERS:
        values = [row[order]["metrics"] for row in panels.values()]
        def beats(names):
            return sum(all(v["substitution"]["brier"]<v[k]["brier"] for k in names) for v in values)
        result[order] = dict(pooled=beats(("pooled",)),experts=beats(NAMES),
                             singles=beats(("first","second")),panels=len(values))
    return result


def evaluate(archive,relay,reduction,compact,teacher,folder):
    source,saved,constants,prior,data = bind(relay,reduction,compact,teacher)
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"lock")
    with np.load(folder/"experts.npz",allow_pickle=False) as f:
        states = {k:f[k] for k in f.files}
    check(stamp(states)==frozen["stamp"],"expert state")
    previous = json.loads((TEACHER/"results.json").read_text())
    start = perf_counter_ns()
    core = Native()
    clocks,panels = {},{}
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            panel = domain+"_"+target
            old = previous["panels"][panel]
            histories = set()
            for donor in donors(target):
                histories.update(data[domain+"_"+donor+"_history"])
            x,y,ids,_,meta = target_rows(rows[target],histories)
            check(meta==old["target"] and audit[target]==old["audit"],"target drift")
            contract(x)
            runs = {key:[] for key in ORDERS}
            for seed in SEEDS:
                tag = f"{panel}_{seed}"
                expert,other,clock = trial(core,states,data,tag,x,*params(saved,constants,seed))
                for order in ORDERS:
                    values,evidence,clock[order] = play(expert,other,ids,y,order)
                    runs[order].append((values,evidence))
                clocks[tag] = clock
            results = {key:summarize(v) for key,v in runs.items()}
            drift = max(abs(row["metrics"][k][s]-old["primary"]["metrics"][original][s])
                        for row in results.values()
                        for k,original in (("first","first"),("second","second"),("pooled","pair"))
                        for s in ("hit","brier"))
            check(drift<TOL,"control drift")
            counts = np.bincount(ids)
            costs = dict(rows=len(y),projection_bytes=35*len(y),response_bytes=8*len(y),
                         label_bits=len(y),label_bytes_by_task=int(((counts+7)//8).sum()))
            panels[panel] = dict(**results,costs=costs,drift=drift)
    log = dict(total=perf_counter_ns()-start,panels=clocks,
               train=json.loads((folder/"train.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],panels=panels,gates=gates(panels),
                counterexample=counterexample())


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
