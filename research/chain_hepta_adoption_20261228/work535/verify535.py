"""Reconcile staged delivery with frozen criteria and P519 endpoint identities."""
from pathlib import Path
import base64
import hashlib
import json
import math
import zlib

ROOT=Path(__file__).resolve().parent
SEEDS=[2963,2965,2967]
BITS=[0,4,8,12,16,23]


def need(x,what):
    if not x:
        raise ValueError(what)


def get(n):
    p=ROOT/n
    if not p.exists():
        p=ROOT/Path(n).name
    b=p.read_bytes()
    return json.loads(zlib.decompress(base64.b64decode(b.strip(),validate=True)))


def stable(r):
    return {k:v for k,v in r.items() if k not in ('wall','cpu','cpu_ns','wall_ns','ladder')}


def compatible(x):
    return all(len(y)==2 and all(math.isfinite(z) and z>=0 for z in y)
               for y in [x["before"],x["exact"]]+[r["loss"] for r in x["stages"]])


def accept(candidate,old,exact):
    return candidate<old and candidate-exact<=0.001


def select(stages,prior,reference):
    # Validation is the sole selection input. No test losses are passed here.
    return next((i for i,v in enumerate(stages) if accept(v,prior,reference)),None)


def check(public):
    if public:
        x,prior=get("control535.b64"),get("../work519/control519.b64")
        need(x["schema"]=="P535-control-v1" and prior["source"]==x["source"],"control")
        name="runs"
        cases=[r["ladder"] for r in x["runs"]]
        count=29312
    else:
        x,prior=get("layers535.b64"),get("../work519/sparse519.b64")
        need(x["schema"]=="P535-v1" and prior["pre"]==x["pre"] and x["removed"] and x["complete"],"native")
        need(x["program"]==hashlib.sha256((ROOT/"layers535.py").read_bytes()).hexdigest(),"source")
        name="seeds"
        cases=x["cases"]
        count=25088
    need(x["phase"]=="complete" and len(cases)==3 and [r["seed"] for r in x[name]]==SEEDS,"seeds")
    need([stable(r) for r in x[name]]==[stable(r) for r in prior[name]],"trace")
    previous={tuple(r["key"]):r for r in prior["cases"]}
    rows=[]
    for i,(seed,c) in enumerate(zip(SEEDS,cases)):
        a=previous[(seed,seed,300)]
        need(c["base"]==a["base"] and c["target"]==a["target"] and c["raw"]==count*4,"endpoint")
        levels=c["stages"]
        need([s["mantissa"] for s in levels]==BITS and compatible(c),"grid")
        need(levels[-1]["digest"]==c["target"] and levels[-1]["loss"]==c["exact"],"lossless")
        if public:
            r=x["runs"][i]
            need(c["exact"]==[r["validation"][-1][1],r["test"]] and
                 c["before"][0]==r["validation"][-2][1],"legacy scores")
        prev=72
        for s,w in zip(levels,(9,4,4,4,4,7)):
            now=s["wire"]
            need(37+4*w<=now-prev<=37+(3+count//8)*w,"wire")
            prev=now
        v=select([s["loss"][0] for s in levels],c["before"][0],c["exact"][0])
        passed=v is not None and accept(levels[v]["loss"][1],c["before"][1],c["exact"][1])
        values=levels[v]["loss"] if v is not None else c["before"]
        rows.append(dict(seed=seed,selected=BITS[v] if v is not None else None,
            selected_wire=levels[v]["wire"] if v is not None else None,
            passed_recheck=passed,prior_body=a["prior"],wire=[s["wire"] for s in levels],
            exact=c["exact"],before=c["before"],chosen=values,
            chosen_minus_exact=[values[j]-c["exact"][j] for j in range(2)],
            chosen_minus_previous=[values[j]-c["before"][j] for j in range(2)],
            every_loss=[s["loss"] for s in levels]))
    return dict(rows=rows,raw_total=count*4*3,prior_body_total=sum(r["prior_body"] for r in rows),
                exact_wire_total=sum(r["wire"][-1] for r in rows),
                selected_wire_total=sum(r["selected_wire"] for r in rows)
                if all(r["selected"] is not None for r in rows) else None,
                recheck_passes=sum(r["passed_recheck"] for r in rows))


if __name__=="__main__":
    print(json.dumps(dict(native=check(False),public=check(True)),sort_keys=True,separators=(",",":")))
