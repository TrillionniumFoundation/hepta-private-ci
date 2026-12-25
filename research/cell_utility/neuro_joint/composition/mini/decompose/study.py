"""Ordered decomposition on the same tasks, labels and application bytes."""
import json
from pathlib import Path
import sys

import numpy as np

from ..adapt.study import BUDGETS, SEEDS, supplier
from ..horizon.cuts import read
from ..source import DOMAINS, WORDS, check
from ..study import collapse
from ..suffix.study import novelty, subset
from .views import ARMS,DRAWS,NULLS,PATH,freeze,join,standalone


ACROSS = ("pooled","equal","routed")
TESTS = ("local","uniform","marginal","root","background","phase","pooled","equal")
STEPS = tuple(zip(PATH,PATH[1:]))


def assess(rows,mapping,y,keys):
    scores = []
    for key in keys:
        q = rows[key]
        check(np.allclose(q.sum(axis=1),1.,rtol=0,atol=1e-12) and (q>=0).all(),"mass")
        top = (q>=q.max(axis=1,keepdims=True)-1e-15).argmax(axis=1)
        loss = 1+(q*q).sum(axis=1)[mapping]-2*q[mapping,y]
        scores.append(np.stack((top[mapping]==y,loss),axis=1))
    return np.stack(scores,axis=1)


def effects(rows,mapping,y,scores):
    terms = []
    for i,(previous,next_policy) in enumerate(STEPS):
        p = rows[previous]
        d = rows[next_policy]-p
        linear = 2*((p*d).sum(axis=1)[mapping]-d[mapping,y])
        squared = (d*d).sum(axis=1)[mapping]
        check(np.allclose(linear+squared,scores[:,i+1,1]-scores[:,i,1],rtol=0,atol=1e-12),
              "misattributed Brier")
        terms.append(np.column_stack((linear,squared)))
    out = np.stack(terms,axis=1)
    check(np.allclose(out.sum(axis=(1,2)),scores[:,4,1]-scores[:,0,1],rtol=0,atol=1e-12),
          "telescoping failure")
    return out


def measure(models,y):
    _,local,main,controls,index = models
    exact,decomposed = {},{}
    for m in BUDGETS:
        scores,parts = [],[]
        for seed in SEEDS:
            rows = main.issue(local[m,seed])
            row = assess(rows,index,y,ARMS)
            scores.append(row)
            parts.append(effects(rows,index,y,row))
        exact[m] = np.mean(scores,axis=0)
        decomposed[m] = np.mean(parts,axis=0)
    shuffles = {}
    for kind,sources in controls.items():
        distributions = []
        for view in sources:
            observations = [assess(view.issue(local[16,s]),index,y,ACROSS) for s in SEEDS]
            distributions.append(np.mean(observations,axis=0))
        shuffles[kind] = np.stack(distributions,axis=1)
    return exact,decomposed,shuffles


def paired(delta):
    draws = np.random.default_rng(2412673).integers(0,len(delta),(4000,len(delta)))
    bootstrap = delta[draws].mean(axis=1)
    return {key:[float(delta[:,i].mean()),*np.quantile(bootstrap[:,i],[.025,.975]).tolist()]
            for i,key in enumerate(("hit","brier"))}


def summarize(scores,terms,shuffles,ids,mask,roster):
    if not mask.any():
        return dict(trials=0,tasks=0)
    keys = ids[mask]
    def group(x):
        return collapse(x[mask].reshape(len(keys),-1),keys).reshape(-1,*x.shape[1:])
    policy = group(scores)
    attribution = group(terms).mean(axis=0)
    report = {}
    for k,row in zip(ARMS,policy.mean(axis=0),strict=True):
        result = dict(hit=float(row[0]),brier=float(row[1]))
        if roster:
            result["population_hit"] = float(scores[:,ARMS.index(k),0].sum()/roster)
        report[k] = result
    changes = {a+"_to_"+b:dict(linear=float(t[0]),squared=float(t[1]),change=float(t.sum()))
               for (a,b),t in zip(STEPS,attribution,strict=True)}
    summary = dict(trials=len(keys),tasks=len(policy),scores=report,decomposition=changes)
    if shuffles:
        reference = policy[:,ARMS.index("routed")]
        tests = {k:paired(reference-policy[:,ARMS.index(k)]) for k in TESTS}
        random = {}
        for kind,tables in shuffles.items():
            grouped = group(tables)
            variants = grouped.mean(axis=0)
            rows = {}
            for i,name in enumerate(ACROSS):
                delta = policy[:,ARMS.index(name)]-grouped[:,:,i].mean(axis=1)
                v = variants[:,i]
                rows[name] = dict(hit=float(v[:,0].mean()),brier=float(v[:,1].mean()),
                          hit_range=[float(v[:,0].min()),float(v[:,0].max())],
                          brier_range=[float(v[:,1].min()),float(v[:,1].max())],
                          lower_brier=int((v[:,1]<report[name]["brier"]-1e-12).sum()),
                          paired=paired(delta))
            random[kind] = rows
        summary.update(paired=tests,random=random)
    return summary


def collect(panels,models,donors):
    measured = {d:measure(models[d],panels[d].paths) for d in DOMAINS}
    masks = {}
    for d,t in panels.items():
        source = join(donors[d])
        _,inputs = novelty([row[-1] for row in source.inputs],[row[-1] for row in t.inputs])
        _,targets = novelty(WORDS[source.paths],WORDS[t.paths])
        masks[d] = dict(all=np.ones(len(t.inputs),dtype=bool),input=inputs,target=targets)
    result = {}
    for key in ("overall",*DOMAINS):
        names = DOMAINS if key=="overall" else (key,)
        ids = np.concatenate([panels[d].tasks for d in names])
        total = sum(len(panels[d].roster) for d in names)
        def concat(position,index):
            return np.concatenate([measured[d][position][index] for d in names])
        report = {}
        for m in BUDGETS:
            scores,terms = concat(0,m),concat(1,m)
            random = {k:concat(2,k) for k in NULLS} if m==16 else None
            cohorts = {}
            for tag in (("all","input","target") if m==16 else ("all",)):
                subset_mask = np.concatenate([masks[d][tag] for d in names])
                cohorts[tag] = summarize(scores,terms,random,ids,subset_mask,
                                         total if tag=="all" else None)
            report[str(m)] = cohorts
        result[key] = report
    return result


def judge(report):
    def compare(name):
        conditions = {}
        for d in ("overall",*DOMAINS):
            panel = report[d]["16"]["all"]["scores"]
            changes = {k:panel["routed"][k]-panel[name][k] for k in ("hit","brier")}
            conditions[d] = changes["brier"]<=(-.001 if d=="overall" else .005) and changes["hit"]>=-.02
        return conditions
    checks = {name:compare(name) for name in TESTS}
    overall = report["overall"]["16"]["all"]
    checks["shuffles"] = {k:overall["scores"]["routed"]["brier"]<overall["random"][k]["routed"]["brier"]
                          for k in NULLS}
    return checks


def run(repo):
    packets = {d:supplier(repo,d) for d in DOMAINS}
    price = {d:dict(**p[1],standalone=standalone(p[0])) for d,p in packets.items()}
    pairs = {d:tuple(p[0] for k,p in packets.items() if k!=d) for d in DOMAINS}
    hidden = read(repo,"evaluation",False)[5]
    models = {d:freeze(repo,d,pairs[d],subset(hidden,[d])) for d in DOMAINS}
    data = read(repo,"evaluation",True)[5]
    check(data.inputs==hidden.inputs and data.ids==hidden.ids and
          not set(data.tasks)&set.union(*(v[0] for v in models.values())),"split or input drift")
    panels = {d:subset(data,[d]) for d in DOMAINS}
    report = collect(panels,models,pairs)
    tests = judge(report)
    return dict(results=report,wire=price,draws=len(DRAWS),tests=tests,
                passed=all(all(v.values()) for v in tests.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
