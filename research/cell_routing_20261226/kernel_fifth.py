"""One frozen source-clustered evaluation. No per-source model or threshold choice."""
from dataclasses import replace
from pathlib import Path
import sys

import numpy as np

from kernel_trial import panel,setup
from massive_data import ROOT,checked,unpack
from massive_encoder import VERSION
from massive_fifth import F,PANEL,T,V
from massive_guard import fourth
from massive_panel import LANG,body,digest,order,require
from massive_prior import matrix

HISTORY="c45b6506acff3c453070ec33c7b0b655120b5e58c258a6d7a39ff7754e442375"
CLOCK="155b7dce702cab77dc16ecd840fef2a6ccf4e0d94621bc708176bc6745a420ec"
SAMPLE="976b52f985368a95a2fd709e88389862953d98a8702eb3b633919de67a6aeee7"


def validate(doc,known):
    selected=doc["selection"]
    ids=[str(k) for k,j in selected]
    require(len(set(ids))==len(ids)==360 and ids==sorted(ids,key=order)
            and known.isdisjoint(ids),"source overlap, count or order")
    require(all(type(k) is int and type(j) is int and 0<=j<60 for k,j in selected),
            "source format")
    count=doc["count"]
    require(count==10*len(ids) and all(len(doc[k])==count and set(doc[k])<={"0","1"}
            for k in ("exact","normalized")),"duplicate flags")
    exact=np.array([s=="1" for s in doc["exact"]])
    earlier=np.array([s=="1" for s in doc["normalized"]])
    require(not np.any(exact&~earlier) and earlier.sum()==54,"normalization")
    require(digest(doc)==SAMPLE,"frozen public selection")
    return exact,earlier


def fifth(task,root,pin):
    r=checked(root/"massive_g.json",pin)
    require((r["key"],r["panel"],r["prior"],r["source"])==("g",PANEL,[V,T,F],VERSION),
            "version")
    previous=fourth(task)
    known={str(row[1]) for row in task.examples}
    for k,tag,sha in (("v","second",V),("t","third",T),("f","fourth",F)):
        past=checked(ROOT/f"massive_{k}.json",sha)[tag]["selection"]
        known.update(str(i) for i,j in past)
    d=r["fifth"]
    exact,earlier=validate(d,known)
    raw=unpack(root,"massive_g_features",r["streams"]["features"],(3600,63),"i1",True)
    require(np.max(abs(raw.astype(int)))<=124,"coordinates")
    return replace(previous,description=d,examples=matrix(raw),language=np.tile(np.arange(10),360),
                   y=np.repeat([j for k,j in d["selection"]],10),exact=exact,earlier=earlier)


def decision(result,times):
    med=times["medians_ns"]
    faster=all(med["kernel"][j]<med["bp"][j] for j in (0,2))
    require(times["loops"]==31 and times["faster"]==faster,"clock")
    quality=result["all"]["quality"]
    return dict(primary=quality,clean=result["clean"]["quality"],
                signs=result["all"]["both_tails"],clean_signs=result["clean"]["both_tails"],
                timing=faster,speed_at_quality=quality and faster)


def evaluate(root,pin):
    past=checked(ROOT/"kernel_history.json",HISTORY)
    times=checked(ROOT/"kernel_clock.json",CLOCK)
    task,_,_,choice,heads,live,hits,_=setup()
    require(choice==past["settings"] and hits==past["development"],"development replay")
    data=fifth(task,root,pin)
    result=panel(data,heads,live,task.owner)
    require(sum(result["clean"]["counts"])==3546,"clean count")
    return dict(meta=pin,history=HISTORY,clock=CLOCK,languages=LANG,result=result,
                decision=decision(result,times))


if __name__=="__main__":
    if len(sys.argv)!=3:
        raise SystemExit("kernel_fifth.py folder metadata_sha256")
    sys.stdout.buffer.write(body(evaluate(Path(sys.argv[1]),sys.argv[2]))+b"\n")
