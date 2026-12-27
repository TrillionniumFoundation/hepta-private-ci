"""Differentially private law in an ideal model, public simulation only."""
import json
from pathlib import Path
import sys

import numpy as np

from ..adapt.study import SEEDS, collect, supplier
from ..adapt.weights import blend, conditional, position
from ..decompose.views import calibration, join
from ..horizon.cuts import read
from ..horizon.predict import train
from ..source import DOMAINS, WORDS, check
from ..study import collapse
from ..suffix.study import novelty,subset
from .protocol import (DRAWS, PRIMARY, TABLES, contribution, epsilon, prior,
                       release, wire)
from .scoring import K, average, dense


BUDGETS = (0,8,16)


def supply(repo,domain):
    ids,samples = collect(repo,domain,True)
    groups = [contribution([samples[key,t][1] for t in range(4) if (key,t) in samples])
              for key in ids]
    versions = [sum(groups[j:]) for j in range(4)]
    for j,row in enumerate(groups[:3]):
        check(np.array_equal(versions[j]-row,versions[j+1]),"donor restoration")
    return np.stack(versions),[int(t.sum()) for t in groups[:3]]


def consumer(repo,d,hidden,parts):
    unique = sorted(set(hidden.inputs))
    lookup = {x:i for i,x in enumerate(unique)}
    keys = np.array([lookup[x] for x in hidden.inputs])
    ids,policies = calibration(repo,d,unique)
    laws = {m:[policies[m,s].p for s in (SEEDS if m else SEEDS[:1])] for m in BUDGETS}
    pooled = join(parts)
    check(hidden.paths is None,"evaluation disclosed")
    extra = conditional(train(pooled),unique)
    return ids,laws,keys,extra,pooled


def signals(tables,groups,bits,b,schedule=0,version=0,removed=0):
    messages = []
    for src,ledger in enumerate(tables):
        values = release(ledger[removed],groups,b,src,version,schedule)
        decoded,size = wire(values,groups,bits,version)
        if bits==16:
            expected = np.maximum(values,0)
            check(np.all(expected<=65535),"uint16 overflow relative to unbounded counts")
            if groups==9:
                check(np.array_equal(expected,decoded),"raw count mismatch")
        messages.append(decoded)
    return [prior(sum(v for i,v in enumerate(messages) if i!=d)) for d in range(3)],2*size


def measured(predictions,targets,clients,m):
    return np.concatenate([average(q,client[1],client[2],target.paths,m)
                          for q,target,client in zip(predictions,targets,clients,strict=True)],axis=1)


def controls(targets,clients,m):
    results = []
    for panel,client in zip(targets,clients,strict=True):
        _,laws,index,pooled,_ = client
        rows = []
        for local in laws[m]:
            w = 4/(m+4)
            rows.append([dense(x[index],panel.paths)
                         for x in (local,blend(1/K,local,w),blend(pooled,local,w))])
        results.append(np.mean(rows,axis=0))
    all_rows = np.concatenate(results,axis=1)
    return {name:all_rows[i:i+1] for i,name in enumerate(("local","uniform","pooled"))}


def masks(targets,clients):
    domains = np.concatenate([t.domains for t in targets])
    groups = {"overall":np.ones(len(domains),dtype=bool)}
    groups.update({name:domains==name for name in DOMAINS})
    inputs,labels = [],[]
    for t,client in zip(targets,clients,strict=True):
        source = client[-1]
        inputs.append(novelty([x[-1] for x in source.inputs],[x[-1] for x in t.inputs])[1])
        labels.append(novelty(WORDS[source.paths],WORDS[t.paths])[1])
    groups.update(input=np.concatenate(inputs),target=np.concatenate(labels))
    coverage = {d:len(t.roster) for d,t in zip(DOMAINS,targets,strict=True)}
    coverage["overall"] = sum(coverage.values())
    return np.concatenate([t.tasks for t in targets]),groups,coverage


def task_rows(values,idx,ids):
    # Draws x tasks x metrics. Deployment averaging precedes draw summaries.
    active = values[:,idx,:].transpose(1,0,2)
    return collapse(active.reshape(len(active),-1),ids[idx]).reshape(-1,len(values),2).transpose(1,0,2)


def summary(values,meta,all_groups):
    ids,groups,coverage = meta
    result = {}
    for name,idx in groups.items():
        if not all_groups and name!="overall":
            continue
        rows = task_rows(values,idx,ids)
        means = rows.mean(axis=1)
        hit,brier = means.mean(axis=0)
        out = dict(hit=float(hit),brier=float(brier))
        if name in coverage:
            out["population_hit"] = float(values[:,idx,0].sum(axis=1).mean()/coverage[name])
        if len(values)>1:
            out.update(hit_range=np.quantile(means[:,0],[.05,.95]).tolist(),
                       brier_range=np.quantile(means[:,1],[.05,.95]).tolist())
        result[name] = out
    return result


def compare(a,b,meta):
    ids,groups,_ = meta
    result = {}
    for name,idx in groups.items():
        delta = task_rows(a,idx,ids).mean(axis=0)-task_rows(b,idx,ids).mean(axis=0)
        draw = np.random.default_rng(2412800).integers(0,len(delta),(4000,len(delta)))
        samples = delta[draw].mean(axis=1)
        result[name] = {k:[float(delta[:,i].mean()),*np.quantile(samples[:,i],[.025,.975]).tolist()]
                        for i,k in enumerate(("hit","brier"))}
    return result


def label(n,bits,b):
    return f"g{n}_q{bits}_b{b}"


def fresh(tables,targets,clients,meta):
    panels = {str(m):{} for m in BUDGETS}
    controls16 = {}
    charge = dict(local=0,uniform=0)
    for m in BUDGETS:
        for name,value in controls(targets,clients,m).items():
            panels[str(m)][name] = summary(value,meta,m==16)
            if m==16:
                controls16[name] = value
    for groups,bits in TABLES:
        for b in (0,3,6,12,24):
            name = label(groups,bits,b)
            predictions,price = signals(tables,groups,bits,b)
            charge[name] = price
            if name=="g9_q16_b0":
                for p,client in zip(predictions,clients,strict=True):
                    check(np.array_equal(p[0],position(client[-1].paths)),"original prior drift")
            for m in BUDGETS:
                value = measured(predictions,targets,clients,m)
                panels[str(m)][name] = summary(value,meta,m==16)
                if m==16:
                    controls16[name] = value
    primary = label(*PRIMARY,6)
    compare_to = ("local","uniform","pooled","g9_q16_b0","g4_q5_b0","g9_q8_b6")
    paired = {k:compare(controls16[primary],controls16[k],meta) for k in compare_to}
    tests = {d:paired["g9_q16_b0"][d]["brier"][0]<=.005 and
               paired["g9_q16_b0"][d]["hit"][0]>=-.02 for d in ("overall",*DOMAINS)}
    tests.update({k:paired[k]["overall"]["brier"][0]<=-.001 for k in ("local","uniform")})
    return dict(panels=panels,bytes=charge,paired=paired,tests=tests,passed=all(tests.values()),
                epsilon={str(k):epsilon(k) for k in (3,6,12,24)})


def withdrawal(tables,targets,clients,meta):
    experiments = {}
    for n,schedule in ((1,(3,)),(2,(0,3)),(4,(0,1,2,3))):
        for b in sorted({6,6*n}):
            versions = []
            for step,removed in enumerate(schedule):
                p,price = signals(tables,*PRIMARY,b,schedule=n,version=step,removed=removed)
                value = measured(p,targets,clients,16)
                versions.append(dict(withdrawn=removed,scores=summary(value,meta,step==n-1)))
            experiments[f"r{n}_b{b}"] = dict(epsilon=epsilon(b,n),versions=versions,
                    publications_per_source=n,bytes_per_receiver=n*price,all_transmissions=3*n*price)
    clean = {}
    for g,k in ((9,16),PRIMARY):
        p,_ = signals(tables,g,k,0,removed=3)
        clean[label(g,k,0)] = summary(measured(p,targets,clients,16),meta,True)
    return dict(variants=experiments,removed_baseline=clean)


def run(repo):
    inventory = [supply(repo,d) for d in DOMAINS]
    tables,removed = zip(*inventory,strict=True)
    original = [supplier(repo,d) for d in DOMAINS]
    hidden = read(repo,"evaluation",False)[5]
    clients = [consumer(repo,d,subset(hidden,[d]),[p[0] for i,p in enumerate(original) if i!=j])
               for j,d in enumerate(DOMAINS)]
    revealed = read(repo,"evaluation",True)[5]
    check(hidden.ids==revealed.ids and hidden.inputs==revealed.inputs and
          not set(revealed.tasks)&set.union(*(c[0] for c in clients)),"input drift or split")
    targets = [subset(revealed,[d]) for d in DOMAINS]
    meta = masks(targets,clients)
    ids,groups,coverage = meta
    roster = {k:dict(trials=int(v.sum()),tasks=int(len(set(ids[v]))),population=coverage.get(k))
              for k,v in groups.items()}
    fresh_results = fresh(tables,targets,clients,meta)
    fresh_results["bytes"]["pooled"] = [sum(p[1]["bytes"] for i,p in enumerate(original) if i!=j)
                                          for j in range(3)]
    return dict(coverage=roster,draws=DRAWS,withdrawn_actions=list(removed),fresh=fresh_results,
                withdrawal=withdrawal(tables,targets,clients,meta))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
