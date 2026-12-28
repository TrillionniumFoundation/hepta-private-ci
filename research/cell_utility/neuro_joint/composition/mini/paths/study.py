"""Public simulator replays, blinded donor identities and fixed postprocessing."""
import json
from pathlib import Path
import sys

import numpy as np

from ..adapt.study import collect
from ..flow.study import inspect, prepare
from ..horizon.cuts import read
from ..position.study import (BUDGETS, controls, masks, measured, signals, summary,
                              task_rows)
from ..source import DOMAINS, END, WORDS, check
from ..study import collapse
from ..suffix.study import subset
from .codec import contribution, publish, receive, sensitivity_bound


MAIN = "fixed8"
HERE = Path(__file__).parent


def donor(repo,domain):
    ids,rows = collect(repo,domain,True)
    hist = [contribution([rows[key,t][1] for t in range(4) if (key,t) in rows]) for key in ids]
    current = sum(hist)
    versions = [current]
    for i in range(3):
        current = current-hist[i]
        check(np.array_equal(current,sum(hist[i+1:])),"withdrawal mismatch")
        versions.append(current)
    return versions


def scenario(tables,k,adaptive,protected,rounds=0,bits=6):
    b = (4 if adaptive else 2)*max(rounds,1) if protected else 0
    epochs = {0:(0,),1:(3,),2:(0,3),4:(0,1,2,3)}[rounds]
    wire = 0
    for version,removed in enumerate(epochs):
        sources = [publish(t[removed],k,adaptive,bits,b,i,rounds,version)
                   for i,t in enumerate(tables)]
        widths = {len(raw) for s in sources for raw in s}
        check(len(widths)==1,"variable metadata")
        wire += 2*widths.pop()
    results = [receive(*(s for i,s in enumerate(sources) if i!=j),k,adaptive,bits,version)
               for j in range(3)]
    pricing = dict(bytes_per_receiver=wire,all_transmissions=3*wire,scale=b,
           epsilon=sensitivity_bound(adaptive,b,len(epochs)) if b else None,
           bits=bits,rounds=len(epochs),selected_name_bits=k*10*int(adaptive))
    return [v[0] for v in results],[v[1] for v in results],pricing


def known(support,targets,meta):
    ids,groups,_ = meta
    named = np.concatenate([s[:,p.paths] for s,p in zip(support,targets,strict=True)],axis=1)
    trials = named.mean(axis=0)
    output = {}
    for d,mask in groups.items():
        rate = float(collapse(trials[mask,None],ids[mask]).mean())
        output[d] = dict(singleton=rate,both_residual=1-rate)
    return output


def paired(one,two,meta):
    ids,groups,_ = meta
    result = {}
    for group,mask in groups.items():
        a = task_rows(one,mask,ids).mean(axis=0)-task_rows(two,mask,ids).mean(axis=0)
        draw = np.random.default_rng(2412803).integers(0,len(a),(4000,len(a)))
        means = a[draw].mean(axis=1)
        result[group] = {k:[float(a[:,j].mean()),*np.quantile(means[:,j],[.025,.975]).tolist()]
                         for j,k in enumerate(("hit","brier"))}
    return result


def evaluate(rows,targets,clients,meta,previous,rounds):
    scores,delta = {},{}
    budgets = (0,16) if rounds else BUDGETS
    for m in budgets:
        output = {name:measured(values[0],targets,clients,m) for name,values in rows.items()}
        if not rounds:
            output.update(controls(targets,clients,m))
        panels = {k:summary(v,meta,m!=8) for k,v in output.items()}
        if not rounds:
            old = previous["fresh"]["panels"][str(m)]
            for k in ("uniform","local","pooled","position146","position54"):
                saved = old[dict(position146="g9_q16_b0",position54="g4_q5_b6").get(k,k)]
                inspect(saved,{d:panels[k][d] for d in saved})
        elif m==16:
            saved = previous["withdrawal"]["variants"][f"r{rounds}_b{6*rounds}"]["versions"][-1]
            inspect(saved["scores"],{d:panels["position54"][d] for d in saved["scores"]})
        scores[str(m)] = panels
        if m!=8:
            delta[str(m)] = {k:paired(output[MAIN],v,meta) for k,v in output.items() if k!=MAIN}
    return dict(scores=scores,paired=delta,
                tariffs={k:v[2] for k,v in rows.items()},
                coverage={k:known(v[1],targets,meta) for k,v in rows.items() if v[1] is not None})


def claims(scores):
    tests = {}
    for m,base in (("0","position54"),("16","position146")):
        for d in (("overall",*DOMAINS) if m=="16" else DOMAINS):
            a = scores[m][MAIN][d]
            b = scores[m][base][d]
            tests[m+"_"+d] = a["hit"]>=b["hit"]-.02 and a["brier"]<=b["brier"]+.005
    current = scores["0"][MAIN]["overall"]
    raw = scores["0"]["position146"]["overall"]
    noisy = scores["0"]["position54"]["overall"]
    tests["recover_half"] = current["hit"]>=(raw["hit"]+noisy["hit"])/2
    tests["improve_brier"] = current["brier"]<noisy["brier"]
    return tests


def run(repo):
    original,clients,hidden = prepare(repo)
    hist = [donor(repo,d) for d in DOMAINS]
    for a,b in zip(original,hist,strict=True):
        check(np.array_equal(a[:,0].sum(axis=1),np.sum(b,axis=1)),"changed trials")
    scenarios = {}
    previous = json.loads((HERE.parent/"position"/"results.json").read_text())
    for r in (0,1,2,4):
        rows = {}
        for k,adaptive in ((8,False),(3,True),(3,False),(8,True)):
            name = ("adaptive" if adaptive else "fixed")+str(k)
            if r and name not in (MAIN,"adaptive3"):
                continue
            rows[name] = scenario(hist,k,adaptive,True,r)
            if not r:
                rows[name+"_clean"] = scenario(hist,k,adaptive,False)
        if not r:
            rows["fixed8_exact"] = scenario(hist,8,False,False,bits=16)
            q,price = signals(original,9,16,0)
            rows["position146"] = q,None,dict(bytes_per_receiver=price,all_transmissions=price*3)
        b = 6*max(1,r)
        q,price = signals(original,4,5,b,r,max(0,r-1),3 if r else 0)
        price *= max(r,1)
        rows["position54"] = q,None,dict(bytes_per_receiver=price,all_transmissions=price*3)
        scenarios[r] = rows
    panel = read(repo,"evaluation",True)[5]
    check((hidden.ids,hidden.inputs)==(panel.ids,panel.inputs) and
          not set(panel.tasks)&set.union(*(c[0] for c in clients)),"split or input drift")
    targets = [subset(panel,[d]) for d in DOMAINS]
    meta = masks(targets,clients)
    ids,groups,coverage = meta
    y = np.concatenate([WORDS[t.paths] for t in targets])
    groups["other_tool"] = ((2<=y)&(y<END)).any(axis=1)
    available = {d:dict(tasks=len(set(ids[x])),trials=int(x.sum()),population=coverage.get(d))
                 for d,x in groups.items()}
    results = {str(r):evaluate(rows,targets,clients,meta,previous,r) for r,rows in scenarios.items()}
    tests = claims(results["0"]["scores"])
    return dict(cohorts=available,results=results,tests=tests,passed=all(tests.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
