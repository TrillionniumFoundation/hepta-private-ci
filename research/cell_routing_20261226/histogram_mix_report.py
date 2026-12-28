"""Summarize a paired seed panel. Uncertainty conditional on these particular requests."""
from math import fsum
from pathlib import Path
import json
from random import Random
import sys

from histogram_mix import readback
from histogram_worker import SEEDS,sha
from massive_panel import body,require

DENOM={"en-US":(7276,191),"de-DE":(7702,181),"es-ES":(8119,184)}
SCOPE="ad81d38ce5403b10e38e8163cf4aa896a237c936c492fc2735227e219af9011c"
ARMS=("a","b","weights","joint","pool","routed","backoff")
SAMPLES=10000


def interval(x,draws):
    n=len(x)
    y=sorted(fsum(x[j] for j in row)/n for row in draws)
    return dict(mean=fsum(x)/n,low=y[249],high=y[9749],
                negative=sum(v<0 for v in x),positive=sum(v>0 for v in x))


def validate(rows):
    require([r["seed"] for r in rows]==list(SEEDS),"seeds")
    for r in rows:
        require(len(r["merged"])==64 and r["ns"]>0 and len(r["replays_ns"])==2
                and min(r["replays_ns"])>0,"measurements")
        q=r["quality"]
        require(set(q)==set(ARMS),"arms")
        for name in ARMS:
            require(set(q[name])==set(DENOM),"languages")
            for lang,(m,n) in DENOM.items():
                a=q[name][lang]
                require(0<=a["loss"]<=1 and 0<=a["hits"]<=m and
                        0<=5*a["exact"]<=a["symbols"]<=5*n and
                        all(type(a[k]) is int for k in ("hits","symbols","exact")),"metrics")
                require(a["symbols"]<=4*n+a["exact"],"exact lower bound")
        require(q["backoff"]==rows[0]["quality"]["backoff"],"count predictor")


def summarize(logs,rows):
    readback(logs,SCOPE)
    validate(rows)
    rng=Random(7280528)
    n=len(SEEDS)
    draws=[[rng.randrange(n) for i in range(n)] for j in range(SAMPLES)]
    report={}
    for lang,(m,k) in DENOM.items():
        rec={arm:[r["quality"][arm][lang] for r in rows] for arm in ARMS}
        means={arm:dict(loss=fsum(i["loss"] for i in seq)/n,
                        **{x:sum(i[x] for i in seq) for x in ("hits","symbols","exact")})
               for arm,seq in rec.items()}
        contrast={}
        for a,b in (("routed","joint"),("routed","pool"),("routed","weights"),
                    ("routed","backoff"),("pool","joint")):
            contrast[a+"-"+b]={z:interval([u[z]-v[z] for u,v in zip(rec[a],rec[b],strict=True)],draws)
                               for z in ("loss","hits","symbols","exact")}
        report[lang]=dict(events=m*n,starts=k*n,means=means,contrast=contrast)
    return dict(languages=report,bootstrap=SAMPLES,seeds=n,steps=[8*n]*2,
                received=[logs[0]["feedback"][k] for k in ("seed","epoch")],
                training_ns=[sum(s["ns"] for r in x["records"] for s in r["steps"]) for x in logs],
                merged_ns=sum(r["ns"] for r in rows),
                replay_ns=[sum(r["replays_ns"][j] for r in rows) for j in range(2)])


def read():
    files={x:Path(x).read_bytes() for x in ("worker0.json","worker1.json","histogram_mix.json")}
    result=summarize([json.loads(files[f"worker{j}.json"]) for j in range(2)],
                     json.loads(files["histogram_mix.json"]))
    return dict(result,inputs={k:sha(v) for k,v in files.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(body(read())+b"\n")
