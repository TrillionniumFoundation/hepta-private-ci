"""Conditional sensitivity of the previously locked D-S screen to missing recordings."""

import argparse
import math
import os
from pathlib import Path

import numpy as np

import grade_joint as g
import holdout as h
import last_capture as last
import last_fit as fit
import last_grade as grade
import menu
import outcome_table as risk
import panel
import ramp_fit
import repeat_panel
import study as s
import tariff


PLAN=Path(__file__).resolve().with_name("LAST_MISSING_PLAN_ZH.md")


def records(module,n_batches,valid):
    keys=[]
    for actor in last.PEOPLE:
        for j in range(n_batches):
            fn=module.OUT/"captures"/f"speaker{actor:02d}"/f"batch{j:02d}.npz"
            with np.load(fn,allow_pickle=False) as block:
                for name in block["names"][block["good"]==valid]:
                    keys.append((actor,*last.classify(name)))
    return keys


def deliveries(loader,policies):
    base=loader("reference")
    cols={}
    for seed in fit.SEEDS:
        tariff.shape(base,policies[seed])
        arm=loader(seed)
        _,_,values=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
        for mode in fit.KINDS:
            weights,_=g.event_weights(base,policies[seed][mode])
            cols[seed,mode]=(weights*values).sum(1)
    take=base["root"]!=0
    for seed in fit.SEEDS:
        if not np.array_equal(cols[seed,"D"][take],cols[seed,"S"][take]):
            raise ValueError("other initial groups must cancel")
    if not (np.isin(base["root"][::2],(0,1)).all() and np.isin(base["root"][1::2],(2,3)).all()):
        raise ValueError("task groups")
    return {k:base[k] for k in ("actor","root","signal")},cols


def T(q):
    return q*(1-q)


def all_scores(data,cols,multi):
    return np.mean([g.risks(data,cols[k,"D"],multi)-g.risks(data,cols[k,"S"],multi)
                    for k in fit.SEEDS],axis=0)


def report(y):
    q=np.quantile(y[1:],[.05,.025,.975],method="linear")
    return dict(delta=float(y[0]),lower=float(q[0]),interval=q[1:].tolist())


def upper_per_unit(data,values,multi):
    count,amount=risk.aggregate(data["actor"],data["root"],data["signal"],values,last.PEOPLE)
    n=multi@count[:,:4]
    q=(multi@amount[:,:4])/np.maximum(n,1)
    inner=(n*T(q)).sum(1)/np.maximum(n.sum(1),1)
    u=-np.expm1(-4.)/4
    # Empty cells use tangent at zero. Summing a common tangent upper-bounds
    # any simultaneous additions, including previously empty cells.
    cell=(q*q+(1-2*q)*u).max(1)
    return inner*inner+(1-2*inner)*cell


def run(pin):
    current=h.read(grade.REPORT)
    if (s.sha(grade.REPORT)!=pin or current["plans"]!=ramp_fit.ORIGINAL
        or current["source"]!=s.sha(grade.__file__)):
        raise ValueError("identity")
    policies,_=fit.sealed(current["plans"])
    raw=last.verified(current["admission"])
    del raw
    scoring=lambda k:grade.load(k,current["plans"],current["admission"])[0]
    data,cols=deliveries(scoring,policies)
    old,history=deliveries(fit.history,policies)
    unknown=records(last,28,False)
    known=records(panel,16,True)+records(repeat_panel,16,True)
    if (len(known)!=3050 or [v[0] for v in known]!=old["actor"][::2].tolist()
        or len(data["actor"])+2*len(unknown)!=2*2688):
        raise ValueError("calibration or test ordering")
    multi=np.vstack([np.ones(12,dtype=int),risk.resamples(12,32768,fit.BOOT)])
    base=all_scores(data,cols,multi)
    primary=report(base)
    ref=current["contrasts"]["D-S"]
    if max(abs(primary[k]-ref[k]) for k in ("delta","lower"))>2e-13:
        raise ArithmeticError("reference")
    added=np.array([sum(t[0]==a for t in unknown) for a in last.PEOPLE])
    before=np.array([np.sum(data["actor"]==a) for a in last.PEOPLE])
    if not np.all(before+2*added==448):
        raise ValueError("coverage")
    existing=multi@before
    missing=multi@added
    available=existing+2*missing
    lower=T(T(-math.expm1(1/16)/4))
    ceiling={m:np.mean([upper_per_unit(data,cols[k,m],multi) for k in fit.SEEDS],axis=0)
             for m in fit.KINDS}
    lo=(base*existing+missing*np.minimum(lower-ceiling["S"],0))/available
    hi=(base*existing+missing*np.maximum(ceiling["D"]-lower,0))/available
    if np.any(lo>hi+1e-15):
        raise ArithmeticError("bound order")
    safe=np.sort(base[1:][missing[1:]==0])
    location=.05*32767
    j=int(location)
    bound=None
    if len(safe)>=j+2:
        bound=float(safe[j]+(location-j)*(safe[j+1]-safe[j]))
    contrast=np.mean([history[k,"D"]-history[k,"S"] for k in fit.SEEDS],axis=0)
    score=contrast.reshape(-1,2).sum(1)
    packages=[]
    for row in unknown:
        group=[i for i,key in enumerate(known) if key==row]
        order=sorted(group,key=lambda i:score[i])
        if not group:
            raise ValueError("empty match")
        packages.append([order[0],order[(len(order)-1)//2],order[-1]])
    tests={}
    for j,name in enumerate(("lowest","median","highest")):
        ids=np.array([i for row in packages for i in (2*row[j],2*row[j]+1)],int)
        tail={k:np.concatenate((v,old[k][ids])) for k,v in data.items()}
        filled={k:np.concatenate((v,history[k][ids])) for k,v in cols.items()}
        y=all_scores(tail,filled,multi)
        if (np.any(y>hi+1.e-13) or np.any(y<lo-1.e-13)
            or not np.allclose(y[missing==0],base[missing==0],rtol=0,atol=1e-13)):
            raise ArithmeticError("donor outside envelope")
        tests[name]=dict(**report(y),unique=len(np.unique(ids))//2,keys=h.digest(ids.astype("<i8").tobytes()))
    doc=dict(source=s.sha(__file__),plan=s.sha(PLAN),report=pin,speakers=int(np.count_nonzero(added)),
             omissions=len(unknown),same_draws=len(safe),unaffected_upper=bound,baseline=primary,
             pessimistic=report(lo),optimistic=report(hi),matched=tests)
    print(h.save(last.OUT/"omission.json",doc),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    os.umask(0o077)
    run(p.parse_args().report)
