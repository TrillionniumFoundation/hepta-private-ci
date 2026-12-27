"""Compare conditional estimates before any blueprint for service or training use."""
import json
from pathlib import Path
from time import process_time_ns as clock
import sys
import numpy as np
from .probability import levels,build,evaluate,layout_size,nonadditive,removed
from ..data import HERE,require
from ..suffix import fit_sparse,counts_by_order
from ..neural.network import SEEDS,train
from ..neural.study import terms,edits
from ..teachers.fit import DOMAINS,SOURCES,fit,pack,collect
from ..adaptation.study import predictor
from ..collisions import observations


def estimate(counts):
    a = clock()
    plain = build(levels(counts,False))
    b = clock()
    kn = build(levels(counts,True))
    c = clock()
    sizes = dict(plain=layout_size(plain),kn=layout_size(kn))
    return (plain,kn,counts_by_order(counts)),sizes,dict(plain=b-a,kn=c-b)


def views(repo,d,s,known):
    r = collect(repo,d,s,False)
    raw,p = pack(r.content)
    q,idx = np.unique(raw,return_inverse=True)
    grp = np.repeat(r.group[p.group],p.size)
    seen = np.repeat([b in known for b in p.strings],p.size)
    return q,idx.ravel(),grp,seen,np.bincount(grp)


def bootstrap(rates,new,seed):
    comp = [('R',-.01)]+([('G',0.)] if new else [])
    delta = np.column_stack([rates[k]-rates['KN'] for k,_ in comp])
    n = len(delta)
    rng = np.random.default_rng(seed)
    boot = np.empty((10000,len(comp)))
    for i in range(0,len(boot),100):
        boot[i:i+100] = delta[rng.integers(0,n,size=(100,n))].mean(axis=1)
    lo,hi = np.quantile(boot,[.025/10,1-.025/10],axis=0)
    return {k:dict(delta=float(delta[:,j].mean()),interval=[float(lo[j]),float(hi[j])],
                   wins=int((delta[:,j]>0).sum()),units=n,margin=margin,passed=bool(lo[j]>margin))
            for j,(k,margin) in enumerate(comp)}


def measure(v,models,nets,seed,reference,check_g,new=False):
    q,index,group,seen,count = v
    plain,kn,source = models
    require(np.all(count>0) and seen.any() and not seen.all(),"mask")
    stats,rates,timing = {},{},{}
    def describe(k,p):
        require(np.isfinite(p).all() and np.all((p>0)&(p<=1)),"support")
        loss = (-np.log2(p))[index]
        r = np.bincount(group,weights=loss)/count
        rates[k] = r
        stats[k] = dict(loss=float(loss.mean()),macro=float(r.mean()),unseen=float(loss[~seen].mean()),
                        seen=float(loss[seen].mean()))
    for k,table,d in [('KN',kn,.75),('KN50',kn,.5),('KN90',kn,.9),
                      ('absolute',plain,.75),('escape',plain,None)]:
        start = clock()
        full,half = evaluate(table,q,d)
        timing[k] = clock()-start
        describe(k,full)
        describe(k+'_half',half)
    inputs = terms(source,q)
    describe("G",inputs[0])
    require(abs(stats['G']['macro']-check_g)<1e-10,"G")
    for i,(net,target) in enumerate(zip(nets,reference,strict=True)):
        t = clock()
        hybrid = edits(inputs,predictor(net,q))['R']
        timing["R"+str(i)] = clock()-t
        name = 'R'+str(i)
        describe(name,hybrid)
        for k in ("loss","seen","unseen","macro"):
            external = "task" if k=="macro" and "task" in target else k
            require(abs(stats[name][k]-target[external])<1e-10,"R "+k)
    stats['R'] = {k:float(np.mean([stats['R'+str(i)][k] for i in range(len(nets))])) for k in stats['G']}
    rates['R'] = np.mean([rates['R'+str(i)] for i in range(len(nets))],axis=0)
    tests = bootstrap(rates,new,seed)
    passed = all(x['passed'] for x in tests.values()) and (not new or stats['KN']['unseen']<stats['G']['unseen'])
    return dict(queries=len(q),targets=len(index),metrics=stats,tests=tests,passed=passed),timing


def inputs(parts,total,seeds):
    models,sizes,timing = estimate(total)
    info = dict(layout=sizes,excess=nonadditive(parts,total),
                remaining=[removed(parts,total,i) for i in range(len(parts))])
    nets = []
    timing['fit'] = []
    for seed in seeds:
        net,report,t = train(total,seed)
        timing['fit'].append(t['total'])
        nets.append(net)
        print("reference fit",seed,report['targets'],file=sys.stderr,flush=True)
    return models,nets,info,timing


def run(repo,sgd):
    docs = json.loads((HERE/'adaptation/results.json').read_bytes())
    panels,times,info = {},{},{}
    for di,d in enumerate(DOMAINS):
        (counts,parts,_,seen),summary = fit(repo,d)
        require(summary==json.loads((HERE/'teachers/profile.json').read_bytes())[d],"profile")
        models,nets,info[d],times[d] = inputs(parts,counts,SEEDS[:1])
        for s in SOURCES:
            k = d+'_'+s
            y = views(repo,d,s,seen)
            scores = docs['domains'][d]['panels'][s]['metrics']
            panels[k],times[k] = measure(y,models,nets,24122726+di,[scores["fresh_R"]],
                                           scores["pooled"]["task"],s=="o4")
    x = json.loads((HERE/'neural/results.json').read_bytes())
    parts,counts,seen = fit_sparse(sgd)
    models,nets,info["sgd"],times["sgd"] = inputs(parts,counts,SEEDS)
    for j,k in enumerate(("dev","test")):
        q,idx,grp,seen_mask,_,n = observations(sgd,k,seen)
        ref = [row[k]["metrics"]["R"] for row in x['panels']]
        start = x["panels"][0][k]["metrics"]["G"]["macro"]
        panels[k],times[k] = measure((q,idx,grp,seen_mask,n),models,nets,24122728+j,ref,start)
    return dict(panels=panels,counts=info,cpu_ns=times,passed=all(x["passed"] for x in panels.values()))


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:3])),sort_keys=True,indent=2,allow_nan=False))
