"""Chronological task-level evaluation with no target feedback across answers."""
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np
from .tune import tune,clone,objective
from ..data import require,HERE
from ..neural.network import history,train,score,SEEDS
from ..neural.study import terms,edits
from ..suffix import counts_by_order,merge,fit_sparse
from ..teachers.fit import SOURCES,DOMAINS,collect,fit,same,pack
from ..teachers.score import predict,mean

PRIMARY = "frozen_R"


def evaluate(p,group,seen,values):
    active = np.bincount(group,weights=p.size)
    require(np.all(active>0),"task without response")
    detail,rates = {},{}
    for key,cost in values.items():
        z = np.bincount(group,weights=cost)/active
        rates[key] = z
        detail[key] = dict(task=float(z.mean()),loss=float(cost.sum()/p.size.sum()),
                           unseen=mean(cost,p.size,~seen),seen=mean(cost,p.size,seen))
    for k,v in rates.items():
        gain = v-rates[PRIMARY]
        detail[k].update(wins_for_primary=int((gain>0).sum()),losses_for_primary=int((gain<0).sum()),
                         worst_delta=float(gain.min()),best_delta=float(gain.max()))
    return detail,rates


def gates(rates,source,seed):
    controls = ['pooled','fixed','tune4_R'] if source=="o4" else ['pooled']
    d = np.column_stack([rates[k]-rates[PRIMARY] for k in controls])
    b = np.empty((10000,len(controls)))
    rng = np.random.default_rng(seed)
    for i in range(0,len(b),100):
        b[i:i+100] = d[rng.integers(0,len(d),(100,len(d)))].mean(axis=1)
    a,z = np.quantile(b,[.025/10,1-.025/10],axis=0)
    out = {}
    for j,k in enumerate(controls):
        margin = 0 if source=="o4" and k!="tune4_R" else -.01
        out[k] = dict(delta=float(d[:,j].mean()),interval=[float(a[j]),float(z[j])],
                      margin=margin,passed=bool(a[j]>margin))
    return out


def predictor(net,q):
    return np.exp2(-score(net,history(q),q&511))


def panel(repo,domain,source,model,tables,experts,seed,reference):
    replies = collect(repo,domain,source,False)
    raw,p = pack(replies.content)
    previous,_,_ = predict(model,raw,p.group,p.size)
    values = {k:previous[k] for k in ('pooled','fixed','primary')}
    query,idx = np.unique(raw,return_inverse=True)
    idx = idx.ravel()
    def cost(prob):
        require(np.all((prob>0)&(prob<=1)),"probabilities")
        return np.add.reduceat(-np.log2(prob)[idx],np.cumsum(p.size)-p.size)
    times = {}
    t = clock()
    pooled = terms(tables["all"],query)
    times["inputs"] = clock()-t
    require(np.allclose(cost(pooled[0]),values['pooled'],rtol=0,atol=1e-9),"prior")
    for tag,w in experts.items():
        t = clock()
        prob = predictor(w,query)
        u = clock()
        mixed = edits(pooled,prob)['R']
        times[tag] = dict(network=u-t,adjust=clock()-u)
        values[tag] = cost(prob)
        values[tag+"_R"] = cost(mixed)
        if tag=="frozen":
            for owner in SOURCES[:2]:
                single = terms(tables[owner],query)
                direct = edits(single,prob)['R']
                restored = terms(tables["retained_"+owner],query)
                require(np.array_equal(direct,edits(restored,prob)['R']),"influence")
                values[owner+'_R'] = cost(direct)
                values[owner+'_G'] = cost(single[0])
    group = replies.group[p.group]
    seen = np.array([v in model[3] for v in p.strings])
    metrics,rates = evaluate(p,group,seen,values)
    require(len(rates[PRIMARY])==replies.groups and reference['coverage']==replies.coverage,"coverage")
    for name in ('pooled','primary','fixed'):
        require(all(abs(metrics[name][m]-reference["metrics"][name][m])<1e-10
                    for m in ('task','loss','unseen','seen')),"old controls")
    tests = gates(rates,source,seed)
    unseen = metrics[PRIMARY]['unseen']<metrics['pooled']['unseen']
    return dict(targets=len(idx),queries=len(query),tasks=replies.groups,replies=len(group),metrics=metrics,
                tests=tests,withdrawal_exact=True,unseen=unseen,passed=all(t['passed'] for t in tests.values())
                and (source!='o4' or unseen)),times


def study(repo,base,sgd,di):
    domain = DOMAINS[di]
    seed = 24122717+di
    reference = json.loads((HERE/"teachers/results.json").read_bytes())["panels"]
    totals = json.loads((HERE/"teachers/profile.json").read_bytes())
    cpu = {}
    start = clock()
    model,profile = fit(repo,domain)
    cpu["teacher_projection_with_controls"] = clock()-start
    require(profile==totals[domain],"teacher fit")
    pooled,parts,_,_ = model
    before = clone(base)
    t = clock()
    joined = merge(parts)
    tables = dict(all=counts_by_order(joined))
    cpu["direct_join_and_layout"] = clock()-t
    require(same(joined,pooled),"join")
    cpu['withdraw'] = {}
    for k,name in enumerate(SOURCES[:2]):
        t = clock()
        sub = merge([joined,parts[1-k]],[1,-1])
        tables["retained_"+name] = counts_by_order(sub)
        cpu["withdraw"]["retaining_"+name] = clock()-t
        require(same(sub,parts[k]),"counterfactual")
        tables[name] = counts_by_order(parts[k])
    states,cpu["tuning"] = tune(base,pooled,seed)
    retained,cpu["retrain_retaining_claude"] = tune(base,parts[1],seed,(4,))
    fresh,history0,cpu['fresh'] = train(pooled,SEEDS[0])
    experts = {"frozen":base,"fresh":fresh,**{"tune"+str(j):v for j,v in states.items()}}
    obj = {k:dict(sgd=objective(w,sgd),local=objective(w,pooled)) for k,w in experts.items()}
    obj["claude4"] = dict(sgd=objective(retained[4],sgd),local=objective(retained[4],parts[1]))
    cpu["panels"],panels = {},{}
    for i,source in enumerate(SOURCES):
        s = 24122719+di*3+i
        result,elapsed = panel(repo,domain,source,model,tables,experts,s,reference[domain+'_'+source])
        panels[source] = result
        cpu['panels'][source] = elapsed
    require(same(base,before),"base changed")
    return dict(panels=panels,objectives=obj,fresh_fit=history0,
                passed=all(p['passed'] for p in panels.values())),cpu


def run(repo,sgd_repo):
    now = clock()
    _,sgd,_ = fit_sparse(sgd_repo)
    cpu = dict(sgd_counts=clock()-now)
    base,info,cpu["base_train"] = train(sgd,SEEDS[0])
    require(info==json.loads((HERE/"neural/results.json").read_bytes())["training"][0],"base drift")
    print('verified base',file=sys.stderr,flush=True)
    out = {}
    for i,k in enumerate(DOMAINS):
        out[k],cpu[k] = study(repo,base,sgd,i)
        print('completed',k,file=sys.stderr,flush=True)
    return dict(domains=out,passed=all(x["passed"] for x in out.values()),base=info,cpu_ns=cpu)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:3])),sort_keys=True,indent=2,allow_nan=False))
