"""Task-paired omitted-domain tests. Cohorts are computed only for the audit."""
import json
from pathlib import Path
import sys

import numpy as np

from ..horizon.cuts import Panel,read
from ..horizon.predict import error
from ..numeric import Native
from ..source import DOMAINS,WORDS,check
from ..study import collapse,prefixes
from .decode import freeze,issue


COLUMNS = ("first","two","path","brier")


def subset(data,keep):
    mask = np.isin(data.domains,keep)
    def take(items):
        return tuple(x for x,use in zip(items,mask,strict=True) if use)
    y = None if data.paths is None else data.paths[mask]
    return Panel(data.k,take(data.inputs),y,take(data.ids),tuple(i for i in data.roster if i[0] in keep))


def pairs(row):
    return zip(row[:-1],row[1:],strict=True)


def novelty(source,evaluation):
    observed = {tuple(row) for row in source}
    fragments = {pair for row in observed for pair in pairs(row)}
    new = np.array([tuple(row) not in observed for row in evaluation])
    covered = np.array([all(v in fragments for v in pairs(row)) for row in evaluation])
    return new,new&covered


def evaluate(source,test,outputs):
    mask = dict(all=np.ones(len(test.ids),dtype=bool))
    for key,x,y in (
        ("input",[s[-1] for s in source.inputs],[s[-1] for s in test.inputs]),
        ("category",[s[-2] for s in source.inputs],[s[-2] for s in test.inputs]),
        ("target",WORDS[source.paths],WORDS[test.paths])):
        mask[key+"_new"],mask[key+"_combination"] = novelty(x,y)
    scores = {}
    for k,o in outputs.items():
        short = prefixes(WORDS[o.best],WORDS[test.paths])
        scores[k] = np.column_stack((short[:,:2],error(o,test.paths)))
    return scores,mask


def stats(rows,mask,keys,roster):
    if not mask.any():
        return dict(trials=0,tasks=0)
    result = {}
    task = keys[mask]
    centered = {k:collapse(v[mask],task) for k,v in rows.items()}
    draws = np.random.default_rng(2412634).integers(0,len(centered["pruned"]),(4000,len(centered["pruned"])))
    for name,s in centered.items():
        metrics = {k:float(v) for k,v in zip(COLUMNS,s.mean(axis=0),strict=True)}
        delta = centered["pruned"][:,2:]-s[:,2:]
        estimates = delta[draws].mean(axis=1)
        metrics.update({key:[float(delta[:,i].mean()),*np.quantile(estimates[:,i],[.025,.975]).tolist()]
                        for i,key in enumerate(("path_diff","brier_diff"))})
        if roster:
            metrics["population_hit"] = float(rows[name][:,2].sum()/roster)
        result[name] = metrics
    return dict(trials=int(mask.sum()),tasks=len(centered["pruned"]),population=roster,scores=result)


def audit(sources,targets,forecasts):
    pieces = [evaluate(s,t,f) for s,t,f in zip(sources,targets,forecasts,strict=True)]
    all_rows = {}
    for g in ("overall",*DOMAINS):
        positions = list(range(3)) if g=="overall" else [DOMAINS.index(g)]
        keys = np.concatenate([targets[i].tasks for i in positions])
        population = sum(len(targets[i].roster) for i in positions)
        scores = {k:np.concatenate([pieces[i][0][k] for i in positions]) for k in pieces[0][0]}
        masks = {k:np.concatenate([pieces[i][1][k] for i in positions]) for k in pieces[0][1]}
        all_rows[g] = {name:stats(scores,m,keys,population if name=="all" else None)
                       for name,m in masks.items()}
    return all_rows


def judge(result):
    main = result["overall"]
    criteria = {}
    for name in ("pair","unpruned"):
        overall = main["all"]["scores"][name]
        novelty = main["input_combination"]
        criteria[name] = dict(improvement=overall["path_diff"][0]>=.01,
                              brier=overall["brier_diff"][0]<=0,
                              domains=all(result[g]["all"]["scores"][name]["path_diff"][0]>=-.02
                                          for g in DOMAINS),
                              combinations=bool(novelty["trials"]) and
                                  novelty["scores"][name]["path_diff"][0]>0)
    return criteria


def run(repo,binary):
    native = Native(binary)
    train = read(repo,"fit",True)[5]
    held = [subset(train,[k for k in DOMAINS if k!=d]) for d in DOMAINS]
    for d,source in zip(DOMAINS,held,strict=True):
        check(d not in source.domains,"leaked target source")
    learners = [freeze(data,native) for data in [*held,train]]
    hidden = read(repo,"evaluation",False)[5]
    masked = [subset(hidden,[k]) for k in DOMAINS]
    outcomes = [[issue(learners[i if mode==0 else 3],m.inputs) for i,m in enumerate(masked)]
                for mode in (0,1)]
    revealed = read(repo,"evaluation",True)[5]
    check(not set(train.tasks)&set(revealed.tasks) and hidden.inputs==revealed.inputs
          and hidden.ids==revealed.ids,"task overlap or future dependence")
    labels = [subset(revealed,[k]) for k in DOMAINS]
    omitted = audit(held,labels,outcomes[0])
    pooled = audit([train]*3,labels,outcomes[1])
    tests = judge(omitted)
    details = {}
    for d,frozen in zip((*DOMAINS,"pooled"),learners,strict=True):
        details[d] = {k:t[2] for k,t in frozen[0].items()}
    return dict(native=native.audit(),models=details,omitted=omitted,
                pooled=pooled,tests=tests,passed=all(all(v.values()) for v in tests.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1,allow_nan=False))
