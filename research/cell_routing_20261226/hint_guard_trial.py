"""Diagnose how much of the hindsight frontier a support-only gate realizes."""
from pathlib import Path
import sys

import numpy as np

from hint_frontier import counts,scores
from hint_guard import fit,serve
from hint_replay import SOURCE,SCORES,models
from hint_trial import inputs
from massive_data import checked
from massive_panel import body,digest,require
from pooled_replay import center

FRONTIER="9f25fb13a6e3a477ffbe6f5e2bd31cdf4ab01cda1279a40d87717abc344f796c"


def evaluate(y,actions,before,after):
    old=counts(y,actions,before)
    new=counts(y,actions,after)
    gain={k:v-old[k] for k,v in new.items()}
    plus=counts(y,actions,after&~before)
    minus=counts(y,actions,before&~after)
    require(gain=={k:v-minus[k] for k,v in plus.items()},"transition")
    ok=gain["right"]>0 and gain["wrong"]<=0 and gain["unknown"]<=0
    return dict(previous=old,current=new,net=gain,added=plus,dropped=minus,passes=ok)


def oracle(value,y,keep,actions,before,reference):
    # Recount every attainable set from scratch, without sorting into prefixes.
    masks={"all":np.ones(len(y),bool),"unique":keep}
    good={}
    for part,r in masks.items():
        for method,a in actions.items():
            old=reference[part][method]["reference"]
            require(counts(y[r],a[r],before[r])==old,"reference")
            good[part,method]=(a==y)&r
    wrong={(part,m):(a!=y)&(y>=0)&r for part,r in masks.items() for m,a in actions.items()}
    unknown={part:r&(y<0) for part,r in masks.items()}
    best={k:(-1,) for k in good}
    simultaneous=None
    for t in np.r_[np.unique(value),np.inf]:
        passed=value>=t
        delta=[]
        for (part,m),hits in good.items():
            ref=reference[part][m]["reference"]
            h=int((hits&passed).sum())
            w=int((wrong[part,m]&passed).sum())
            u=int((unknown[part]&passed).sum())
            if w<=ref["wrong"] and u<=ref["unknown"]:
                best[part,m]=max(best[part,m],(h,-w,-u))
                if m in ("adaptive","bp"):
                    delta.append(h-ref["right"])
        if len(delta)==4:
            simultaneous=max(simultaneous or (-len(y),0), (min(delta),sum(delta)))
    for (part,m),(h,w,u) in best.items():
        reported=reference[part][m]["upper_bounds"]["blend"]
        require((h,-w,-u)==(reported["right"],reported["wrong"],reported["unknown"]),"bound")
    return simultaneous[0]


def run(folder,path,frontier):
    source=checked(folder/"hint_source.json",SOURCE)
    trial=checked(path,SCORES)
    ref=checked(frontier,FRONTIER)
    report={}
    for d,item in source["data"].items():
        q=inputs(folder,d,item)
        args=q["x"],q["y"],q["p"]
        rule=fit(*args,q["group"])
        served=serve(*args,q["z"],rule["threshold"])
        values=scores(q)
        require(np.array_equal(values["blend"]>=rule["threshold"],served),"gate arithmetic")
        before=values["original"]>=rule["base"]
        u,p,x=center(q["x"],q["p"],q["z"])
        actions,_=models(u,q["y"],p,x)
        require(trial["cases"][d]["served"]==digest(before.tolist()) and
                trial["cases"][d]["actions"]=={m:digest(a.tolist()) for m,a in actions.items()},
                "frozen choices")
        upper=oracle(values["blend"],q["test"],q["keep"],actions,before,ref["cases"][d])
        panels={}
        for part,take in (("all",np.ones(len(x),bool)),("unique",q["keep"])):
            panels[part]={m:evaluate(q["test"][take],a[take],before[take],served[take])
                          for m,a in actions.items()}
        report[d]=dict(support=rule,accepted=digest(served.tolist()),panels=panels,
                       retrospective_common_floor=upper,
                       passes=all(v[k]["passes"] for v in panels.values() for k in ("adaptive","bp")))
    return dict(retrospective=True,frontier=FRONTIER,cases=report)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
