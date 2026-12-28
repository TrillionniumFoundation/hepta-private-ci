"""Support-estimated shrinkage and one shared unknown threshold on HINT3 v2."""
from fractions import Fraction
from math import comb
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

from hint_readout import abstain_calibration,accept,fit,variants
from hint_source import REV,SIZES
from massive_data import checked
from massive_panel import body,digest,require
from menu_direct import winner
from pooled_compact import local
from pooled_trial import center
from wide_edit import direct,gradient
from wide_source import pin


def inputs(folder,domain,cert):
    n,m,k,out=SIZES[domain]
    with np.load(folder/(domain+".npz"),allow_pickle=False) as f:
        q={name:f[name] for name in f.files}
    require(set(q)=={"x","y","group","p","test","z","keep"},"inventory")
    for key,size in (("x",n),("p",k),("z",m)):
        a=q[key]
        require(a.shape==(size,384) and a.dtype==np.float64 and np.isfinite(a).all()
                and pin(a)==cert["features"][key]["vectors"],key)
    for name,size in (("y",n),("group",n),("test",m),("keep",m)):
        a=q[name]
        require(a.shape==(size,) and a.dtype==(bool if name=="keep" else np.int64)
                and digest(a.tolist())==cert["labels"][name],name)
    require(set(q["y"].tolist())==set(range(k)) and int((q["test"]<0).sum())==out,"classes")
    return q


def gain(y,case,a,b,k):
    hits=case&(a==y)
    old=case&(b==y)
    diff=np.bincount(y[hits],minlength=k)-np.bincount(y[old],minlength=k)
    w,l=int((diff>0).sum()),int((diff<0).sum())
    p=Fraction(sum(comb(w+l,n) for n in range(w,w+l+1)),2**(w+l))
    return dict(delta=diff.tolist(),net=int(diff.sum()),wins=w,losses=l,tail=str(p),
                saved=int((hits&~old).sum()),lost=int((old&~hits).sum()))


def score(y,keep,served,pred,k):
    inside=keep&(y>=0)
    outside=keep&(y<0)
    i,o=int(inside.sum()),int(outside.sum())
    yes=int((inside&served).sum())
    no=int((outside&~served).sum())
    require(i>0 and o>0,"mixture")
    arms={}
    for name,a in pred.items():
        h=int((inside&served&(a==y)).sum())
        all_hits=int((inside&(a==y)).sum())
        arms[name]=dict(correct=h,wrong=yes-h,closed=all_hits,
                        balanced=str((Fraction(h,i)+Fraction(no,o))/2))
    g=gain(y,inside&served,pred["adaptive"],pred["bp"],k)
    main=arms["adaptive"]
    passed=(g["net"]>0 and Fraction(g["tail"])<=Fraction(1,60)
            and Fraction(main["balanced"])>Fraction(1,2)
            and main["correct"]>=max(arms[a]["correct"] for a in ("fixed","pooled","prior"))
            and main["closed"]>=arms["bp"]["closed"])
    return dict(inside=i,outside=o,answered=yes,missed=i-yes,refused=no,false_calls=o-no,
                arms=arms,gain=g,passed=passed)


def benchmark(train,x,gold):
    # Detector is identical for both and reported separately. No test truth here.
    times={"adaptive":[],"bp":[]}
    fns={"adaptive":fit,"bp":lambda *args:gradient(*args,[0,16,16])}
    for turn in range(-2,20):
        for method in list(times)[::1-2*(turn%2)]:
            t=perf_counter_ns()
            model=fns[method](*train)
            mid=perf_counter_ns()
            y=model.act(x)
            finish=perf_counter_ns()
            require(t<mid<finish and np.array_equal(y,gold[method]),"replay")
            if turn>=0:
                times[method].append([mid-t,finish-t])
            del model
    return dict(samples=times,medians={name:[median(v) for v in zip(*rows,strict=True)]
                                       for name,rows in times.items()})


def run(q,clock=False):
    t=perf_counter_ns()
    rule=abstain_calibration(q["x"],q["y"],q["group"])
    split=perf_counter_ns()
    served=accept(q["x"],q["z"],rule["threshold"])
    end=perf_counter_ns()
    train,x=center(q["x"],q["y"],q["p"],q["z"])
    pred,params=variants(*train,x)
    pred["bp"]=gradient(*train,[0,16,16]).act(x)
    pred["pooled"]=local(*train,("within",1.,.5)).act(x)
    pred["fixed"]=direct(*train,(0.,1.,0.)).act(x)
    pred["prior"]=winner(x@train[2].T)
    actions={key:digest(a.tolist()) for key,a in pred.items()}
    if clock:
        return dict(actions=actions,shared=[split-t,end-split],**benchmark(train,x,pred))
    scores={name:score(q["test"],flag,served,pred,len(q["p"])) for name,flag in
            (("all",np.ones(len(x),bool)),("unique",q["keep"]))}
    return dict(parameters=params,detector=rule,served=digest(served.tolist()),actions=actions,
                panels=scores,quality=all(s["passed"] for s in scores.values()))


def main(folder,src,mode):
    meta=checked(folder/"hint_source.json",src)
    require(meta["source"]==REV and mode in ("measure","test"),"protocol")
    return dict(source=src,cases={d:run(inputs(folder,d,meta["data"][d]),mode=="measure")
                                  for d in SIZES})


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(Path(sys.argv[1]),*sys.argv[2:]))+b"\n")
