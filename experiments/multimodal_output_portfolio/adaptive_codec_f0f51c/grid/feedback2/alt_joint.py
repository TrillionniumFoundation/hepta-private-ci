"""Independent literal branches on hard packets and paired speaker resampling."""

import argparse
import math
import os

import numpy as np

import check_prices as cp
import fit_policy as fp
import grade_joint as grade
import holdout as h
import independent
import panel
import study as s


def paths(rule,z,d):
    f=rule[0]
    if not f:
        yield 1.,0,rule[1],0
        return
    yield .125,0,0,1
    high=z&f!=0
    switch=d&f!=0
    k=rule[1+int(high)+2*int(switch)]
    if k<16:
        yield .875,f,k,1
    else:
        yield .875*.125,f,0,2
        yield .875**2,3,0,2


def path_metrics(base,arm,i,vis,mask,attempts):
    scores=[float((arm if 1<<k&mask else base)["quality"][i,vis,k]) for k in range(4)]
    pay=attempts+mask.bit_count()
    if not 0<=pay<=2:
        raise ArithmeticError("units")
    net=math.fsum(scores)*.125+.5*min(scores)-pay/128
    v=(1-math.exp(-4*net))*.25
    return np.array([v,*scores,net,pay,attempts,*(int(mask>>k&1) for k in range(4))])


def direct(base,arm,policy):
    y=np.zeros((len(base["root"]),12))
    for i,(root,band,z,d) in enumerate(zip(base["root"],base["band"],base["signal"],
                                           base["disagree"],strict=True)):
        total=0.
        for option in policy[root]["support"]:
            w=option["tickets"]/2**48
            for p,seen,edit,buys in paths(option["actions"][band],int(z),int(d)):
                y[i]+=p*w*path_metrics(base,arm,i,seen,edit,buys)
                total+=p*w
        if abs(total-1)>1.e-14:
            raise ArithmeticError("incomplete flow")
    return y


def run(estimate):
    summary=h.read(grade.REPORT)
    if s.sha(grade.REPORT)!=estimate or summary["source"]!=s.sha(grade.__file__):
        raise ValueError("measurement")
    args=tuple(summary[k] for k in ("pricing","support","admission"))
    plans=grade.confirm(*args[:2])
    base,_=grade.load("reference",*args)
    ids=np.random.default_rng(814721).integers(12,size=(32768,12))
    multi=np.vstack([np.ones(12,dtype=int),np.column_stack([(ids==j).sum(1) for j in range(12)]),
                     1-np.eye(12,dtype=int)])
    index=np.array([panel.PEOPLE.index(a) for a in base["actor"]])*16+base["root"]*4+base["signal"]
    n=np.bincount(index,minlength=192).reshape(12,16)
    if n.sum()!=len(index) or np.min(n.sum(1))==0:
        raise ArithmeticError("speaker totals")
    store={m:[] for m in cp.MODES}
    averages={m:[] for m in cp.MODES}
    maxima=[]
    for seed in fp.PARENTS:
        arm,_=grade.load(seed,*args)
        for m in cp.MODES:
            measured=direct(base,arm,plans["rows"][seed]["policies"][m])
            mass=np.bincount(index,weights=measured[:,0],minlength=192).reshape(12,16)
            y=independent.recompute(mass,n,multi)
            stats=measured.mean(0)
            stats[0]=y[0]
            old=summary["values"][seed][m]
            detailed=[old["J"],*old["quality"],old["net"],old["paid"],old["buys"],*old["edits"]]
            maxima.append(float(abs(stats-detailed).max()))
            store[m].append(y)
            averages[m].append(stats)
    for m in cp.MODES:
        maxima.append(float(abs(np.mean(averages[m],axis=0)-summary["means"][m]).max()))
    error=0.
    for m in ("S","D","E"):
        ref=summary["contrasts"][m]
        pair=np.array(store["J2"])-np.array(store[m])
        combined=pair.mean(0)
        values=combined[1:32769]
        q=independent.percentile(values,1/60)
        if (q>0)!=ref["passed"]:
            raise ArithmeticError("screen")
        error=max(error,abs(q-ref["lower"]),abs(float(combined[0])-ref["delta"]),
                  abs(independent.percentile(values,.025)-ref["interval"][0]),
                  abs(independent.percentile(values,.975)-ref["interval"][1]),
                  abs(float(combined[32769:].min())-ref["deleted"][0]),
                  abs(float(combined[32769:].max())-ref["deleted"][1]),
                  float(abs(pair[:,0]-ref["seeds"]).max()))
    if error>2e-13 or max(maxima)>2e-12:
        raise ArithmeticError((error,max(maxima)))
    full=dict(source=s.sha(__file__),report=estimate,risk_code=s.sha(independent.__file__),
              count=12*len(multi),branches=12*len(index),endpoints=error,measurement=max(maxima))
    print(h.save(fp.OUT/"alternate.json",full),error,max(maxima),flush=True)


def oracle(estimate,seed):
    # No cross-request capacity. Price on test data only after the primary report.
    summary=h.read(grade.REPORT)
    if s.sha(grade.REPORT)!=estimate or summary["source"]!=s.sha(grade.__file__):
        raise ValueError("post hoc")
    args=tuple(summary[k] for k in ("pricing","support","admission"))
    base,_=grade.load("reference",*args)
    arm,_=grade.load(seed,*args)
    policies=fp.train_group(base,arm,prior=False)
    check=cp.check_model(base,arm,policies,prior=False)
    weights=np.ones((1,12),dtype=np.int64)
    values,_,_=grade.estimates(base,arm,policies,weights)
    counts=np.bincount(base["root"],minlength=4)
    results={}
    for m in cp.MODES:
        optimum=float(np.average([r["optimum"] for r in check[m]],weights=counts))
        actual=values[m]["J"]
        frozen=summary["values"][seed][m]["J"]
        if abs(optimum-actual)>1e-12 or optimum<frozen-1e-12:
            raise ArithmeticError("after-the-fact bound")
        results[m]=dict(best=optimum,transfer=optimum-frozen,
                        attainable=actual,verified=sum(v["checked"] for v in check[m]))
    obj=dict(report=estimate,seed=seed,results=results,policies=policies,source=s.sha(__file__),
             verify=s.sha(cp.__file__),code=s.sha(fp.__file__))
    print(h.save(fp.OUT/("bound_"+seed+".json"),obj),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("estimate")
    p.add_argument("seed",nargs="?",choices=fp.PARENTS)
    opts=p.parse_args()
    os.umask(0o077)
    run(opts.estimate) if opts.seed is None else oracle(opts.estimate,opts.seed)
