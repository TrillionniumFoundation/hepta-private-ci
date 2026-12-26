"""Integrate six old public laws, using the already frozen actions of every estimator."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import choose as f

m,s,z,c,check=f.m,f.s,f.z,f.c,f.check
METHODS=("equal","slots","one_equal","one_slots")
FIELDS=("initial","second","third","cycle","restored","forward","reverse","up","ties","down","worst","best")
SHIFT=("canonical","literal","constant_low","constant_high","variable_low","variable_high","canonical_zero")


def archive(output):
    freeze=json.loads((f.HERE/"selection.json").read_bytes())
    check(freeze["files"]==f.files() and sha256(output.read_bytes()).hexdigest()==freeze["actions"])
    records={}
    with output.open("rb") as src:
        def pull(key,shape,bound):
            x=np.load(src,allow_pickle=False)
            check(x.dtype==np.uint8 and x.shape==shape and x.max()<bound and z.hasharray(x)==key)
            return x
        base=pull(freeze["common"],(433,850),7)
        for k in c.SIZES:
            info=freeze["cohorts"][str(k)]
            heads=pull(info["fused"],(433,2,850),7)
            route=pull(info["route"],(k+432,),k)
            local=pull(info["local"],(k+432,850),7)
            check(tuple(route[:k])==tuple(range(k)))
            records[k]=(heads,route,local,np.array(info["counts"],dtype=np.int64))
        check(not src.read(1))
    return freeze,base,records


def panels(repo,freeze):
    expected,indices=f.project(repo)
    check(indices==freeze["panels"] and z.hasharray(expected)==freeze["public"])
    dataset={k:[] for k in indices}
    env=m.lines.u.environment(repo)
    for literal in (False,True):
        for state in m.examples(env,literal):
            if len(state.state.seen)==3:
                name=state.label()[:-2]+("/literal" if literal else "/canonical")
                dataset[name].append(state)
    for name,states in dataset.items():
        begin,end=indices[name]
        check(np.array_equal(expected[begin:end],[x.features for x in states]))
    return dataset


def hits(counts,actions):
    return counts[np.arange(len(counts)),actions].sum(axis=-1)


def one(local,route,weights):
    k=len(weights)
    totals=local[:k].copy()
    series=[(int(totals.sum()),int(totals@weights))]
    for j in range(k,len(local)):
        totals[route[j]]=local[j]
        series.append((int(totals.sum()),int(totals@weights)))
    return np.asarray(series,dtype=np.int64).T


def compare(series,denominator,base):
    check(series.shape==base.shape==(433,))
    check(np.array_equal(series,series[::-1]) and series[0]==series[216])
    diff=(series-denominator*base)[1:217]
    return [*(int(series[j]) for j in z.MARKS),int(series[1:217].sum()),int(series[217:].sum()),
            int((diff>0).sum()),int((diff==0).sum()),int((diff<0).sum()),int(diff.min()),int(diff.max())]


def results(states,sl,global_actions,models):
    tally=np.array([x.counts for x in states],dtype=np.int64)
    denom=sum(x.mass for x in states)
    check(0<=tally.min() and (tally.sum(axis=1)<=[x.mass for x in states]).all() and denom*72*433<2**62)
    base=hits(tally,global_actions[:,sl])
    control=m.evaluate(states,m.minimal(states[0].mode),True)
    fixed=sum(control["hits"].values())
    cap=int(tally.max(axis=1).sum())
    report=dict(mass=int(denom),structural=int(fixed),cap=cap,pooled=compare(base,1,base),cohorts={})
    deltas={}
    for k,(heads,route,local,weights) in models.items():
        choices=hits(tally,heads[:,:,sl]).T
        alone=one(hits(tally,local[:,sl]),route,weights)
        all_rows=np.r_[choices,alone]
        denominators=(1,1,k,72)
        delta={}
        summaries=[]
        check(weights.min()>0 and weights.sum()==72)
        for name,row,d in zip(METHODS,all_rows,denominators,strict=True):
            check(row.max()<=cap*d)
            summaries.append(compare(row,d,base))
            delta[name]=((row-d*base)[1:217],d)
            if k==1:
                check(not delta[name][0].any())
        deltas[k]=delta
        report["cohorts"][k]=summaries
    return report,deltas


def interval(a,b):
    check(len(a)==len(b)==216)
    u,v=int(sum(a)),int(sum(b))
    low=int(np.minimum(a,b).sum())
    high=int(np.maximum(a,b).sum())
    check(low<=min(u,v)<=max(u,v)<=high)
    zero=None if u==v else str(Fraction(-v,u-v))
    return [u,v,min(u,v),max(u,v),low,high,zero]


def shift(first,second):
    totals={}
    for k in c.SIZES:
        totals[k]=[]
        for method in METHODS:
            canonical,n=first[k][method]
            literal,mult=second[k][method]
            check(n==mult)
            totals[k].append(interval(canonical,literal))
    return totals


def run(repo,output):
    start=s.clock.now()
    freeze,base,models=archive(output)
    groups=panels(repo,freeze)
    setup=s.clock.timing(start)
    tick=s.clock.now()
    report={}
    diffs={}
    for key,states in groups.items():
        sl=slice(*freeze["panels"][key])
        report[key],diffs[key]=results(states,sl,base,models)
        if key.endswith("/canonical"):
            check(report[key]["structural"]==report[key]["cap"])
    sensitivity={}
    for mode in m.MODES:
        u="line/"+mode+"/canonical"
        v="line/"+mode+"/literal"
        check(report[u]["mass"]==report[v]["mass"])
        sensitivity[mode]=shift(diffs[u],diffs[v])
    return dict(actions=freeze["actions"],fields=FIELDS,methods=METHODS,denominators=(1,1,"k",72),
                panels=report,shift=SHIFT,line=sensitivity),dict(
                setup=setup,integration=s.clock.timing(tick),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
