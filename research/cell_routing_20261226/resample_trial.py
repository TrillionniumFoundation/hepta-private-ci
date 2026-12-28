"""Freeze six conditional support experiments. Compare with a fixed Adam readout."""
from fractions import Fraction
from math import comb
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from menu_direct import winner
from pooled_compact import local
from pooled_replay import RESULT
from pooled_trial import center,metrics
from resample_source import DRAWS,SHOTS,SIZES,order
from wide_edit import direct,gradient
from wide_source import pin

POOLS={"c":"9b2901ae1ec65854c848fb763e47f91859674e627272b9b8fa2496d5bcb25707",
       "d":"d4e81ddc874877f781dc3592164aa3438825d4e4ca7564fc374b9bf6328aa128"}
ARMS=("pooled","bp","fixed","quadratic","prior")


def source(folder,tag,cert):
    k,N,M=SIZES[tag]
    require(digest({name:cert[name] for name in ("inputs","labels","skipped")})==POOLS[tag],
            "membership")
    with np.load(folder/(tag+".npz"),allow_pickle=False) as z:
        data={name:z[name] for name in z.files}
    require(set(data)=={"x","p","z","train","ids","test","queries"},"arrays")
    for key,n in (("x",N),("p",k),("z",M)):
        a=data[key]
        require(a.shape==(n,384) and a.dtype==np.float64 and np.isfinite(a).all() and
                pin(a)==cert["features"][key]["hash"],"features")
    for key,n in (("train",N),("ids",N),("test",M),("queries",M)):
        a=data[key]
        require(a.shape==(n,) and a.dtype==np.int64 and
                digest(a.tolist())==cert["labels"][key],"labels")
    return data


def event(row,arms):
    main,bp,*others=row
    return main>bp and main>=max(others) and len(row)==len(arms)


def summarize(rows):
    require(len(rows)==DRAWS,"draws")
    a=[r["hits"] for r in rows]
    diff=[v[0]-v[1] for v in a]
    w=sum(event(v,ARMS) for v in a)
    tail=Fraction(sum(comb(DRAWS,i)*3**i for i in range(w,DRAWS+1)),4**DRAWS)
    return dict(successes=w,tail=str(tail),total_gain=sum(diff),
                range=[min(diff),max(diff)],strict=sum(r["original_gate"] for r in rows),
                win_tie_loss=[sum(v>0 for v in diff),diff.count(0),sum(v<0 for v in diff)],
                passes=120*tail<=1 and sum(diff)>0)


def record(q,indices,params):
    train,x=center(q["x"][indices],q["train"][indices],q["p"],q["z"])
    a=dict(pooled=local(*train,params["pooled"]).act(x),
           bp=gradient(*train,params["bp"]).act(x),
           fixed=direct(*train,(0.,1.,0.)).act(x),
           quadratic=direct(*train,params["edit"]).act(x),
           prior=winner(x@train[2].T))
    z=metrics(q["test"],np.ones(len(x),bool),a)
    return dict(hits=[z["hits"][name] for name in ARMS],original_gate=z["passed"],
                support=digest(q["ids"][indices].tolist()),
                actions=digest({name:a[name].tolist() for name in ARMS}))


def run(folder,src,previous,tag):
    q=source(folder,tag,checked(folder/"resample_source.json",src)["tasks"][tag])
    params=checked(previous,RESULT)["parameters"]
    result={str(n):[] for n in SHOTS}
    for i in range(DRAWS):
        for n,sel in order(tag,i,q["ids"],q["train"],len(q["p"])).items():
            result[str(n)].append(record(q,sel,params))
        if i%8==7:
            print(tag,i+1,flush=True,file=sys.stderr)
    return dict(tag=tag,arms=list(ARMS),previous=RESULT,source=src,
                rows=result,summary={n:summarize(rows) for n,rows in result.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),sys.argv[4]))+b"\n")
