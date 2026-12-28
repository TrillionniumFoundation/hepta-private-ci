"""Neural probabilities and closed form updates on matching five-symbol prefixes."""
import json
from pathlib import Path
import sys
import time

import numpy as np

from ..data import require,HERE
from ..collisions import observations
from ..suffix import fit_sparse,counts_by_order,lookup,suffix,predictions
from .network import history,train,score,SEEDS


def terms(table,q):
    w = table[0]
    prior = (w[q&511]+1/256)/(w.sum()+257/256)
    numbers = {}
    for j in range(1,6):
        k,v,t,n = table[j]
        ids = suffix(q,j)
        numbers[j] = lookup(k,v,ids),lookup(t,n,ids>>9)
    def add(x,j):
        a,b = numbers[j]
        return (a+16*x)/(b+16)
    two = add(add(prior,1),2)
    four = add(add(two,3),4)
    lower = .5*(two+four)
    global_p = .5*(add(two,5)+add(four,5))
    direct = predictions(table,q,1)
    require(np.array_equal(global_p,.5*(direct["primary"]+direct["skip"])),"pooled")
    factors = [16/(numbers[j][1]+16) for j in range(1,6)]
    x1,x2,x3,x4,x5 = factors
    a = x1*x2*x5*(1+x3*x4)/2
    return global_p,prior,a,lower,numbers


def edits(summary,prob):
    g,prior,alpha,lower,nums = summary
    def add(x,j):
        a,b = nums[j]
        return (a+16*x)/(b+16)
    two = add(add(prob,1),2)
    h = .5*(add(add(add(two,3),4),5)+add(two,5))
    final = add(prob,5)
    r = add(.5*(lower+prob),5)
    require(np.allclose(h,g+alpha*(prob-prior),rtol=1e-11,atol=1e-14),"prior propagation")
    require(np.allclose(r,.5*(g+final),rtol=1e-13,atol=1e-15),"last write")
    return dict(G=g,N=prob,half=.5*(prob+g),single=final,H=h,R=r)


def evaluate(views,info,net):
    query,index,group,seen,last,count = views
    a = time.process_time_ns()
    n = np.exp2(-score(net,history(query),query&511))
    b = time.process_time_ns()
    models = edits(info,n)
    c = time.process_time_ns()
    hits,support = info[-1][5]
    masks = dict(seen=seen,unseen=~seen,end=last,prefix=(support>0)[index],
                 new_prefix=(support==0)[index],transition=(hits>0)[index],new_transition=(hits==0)[index])
    stats,rates = {},{}
    for k,p in models.items():
        require(np.all((p>0)&(p<=1)),"likelihood")
        loss = (-np.log2(p))[index]
        per = np.bincount(group,weights=loss)/count
        rates[k] = per
        stats[k] = dict(loss=float(loss.mean()),macro=float(per.mean()),
                        **{key:float(loss[m].mean()) for key,m in masks.items()})
    return (dict(metrics=stats,mass={k:int(v.sum()) for k,v in masks.items()},targets=len(index),
                 mean_neural_H=float(info[2][index].mean()),
                 mean_neural_R=float((8/(support+16))[index].mean())),
            rates,dict(neural=b-a,adjust=c-b,report=time.process_time_ns()-c))


def compare(all_rates,seed):
    rng = np.random.default_rng(seed)
    gains = np.stack([np.column_stack([r["G"]-r["R"],r["N"]-r["R"]]) for r in all_rates])
    d = gains.mean(axis=0)
    boot = np.empty((10000,2))
    for j in range(0,len(boot),100):
        boot[j:j+100] = d[rng.integers(0,len(d),(100,len(d)))].mean(axis=1)
    lo,hi = np.quantile(boot,[.025/4,1-.025/4],axis=0)
    return {k:dict(mean=float(d[:,i].mean()),adjusted=[float(lo[i]),float(hi[i])],
                   by_seed=gains[:,:,i].mean(axis=1).tolist(),passed=bool(lo[i]>0))
            for i,k in enumerate(("G","N"))}


def run(repo):
    c = {}
    start = time.process_time_ns()
    _,total,seen = fit_sparse(repo)
    end = time.process_time_ns()
    table = counts_by_order(total)
    c.update(counts=end-start,order_tables=time.process_time_ns()-end)
    source = json.loads((HERE/"mixer/results.json").read_bytes())["panels"]
    sets,values,results,roster,check = {},{},[],[],{}
    for k in ("dev","test"):
        t = time.process_time_ns()
        v = observations(repo,k,seen)
        inputs = terms(table,v[0])
        sets[k] = v,inputs
        c[k+"_design"] = time.process_time_ns()-t
        values[k] = []
    c["runs"] = []
    for seed in SEEDS:
        w,report,cost = train(total,seed)
        roster.append(report)
        output,elapsed = {},dict(fit=cost)
        for k,(v,inputs) in sets.items():
            obs,rates,clock = evaluate(v,inputs,w)
            reference = source[k]["metrics"]["half"]
            require(all(abs(obs["metrics"]["G"][key]-reference[key])<1e-10
                        for key in ("loss","macro","seen","unseen","end")),"reference")
            output[k] = obs
            elapsed[k] = clock
            values[k].append(rates)
        c["runs"].append(elapsed)
        results.append(output)
        print("completed seed",seed,file=sys.stderr,flush=True)
    for k in values:
        tests = compare(values[k],24122715 if k=="dev" else 24122716)
        metrics = [m[k]["metrics"] for m in results]
        unseen = all(m["R"]["unseen"]<min(m["G"]["unseen"],m["N"]["unseen"]) for m in metrics)
        check[k] = dict(tests=tests,unseen=unseen,passed=all(t["passed"] for t in tests.values()) and unseen)
    return dict(training=roster,panels=results,comparisons=check,passed=all(t["passed"] for t in check.values()),
                cpu_ns=c)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
