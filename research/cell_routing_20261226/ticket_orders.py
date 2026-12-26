"""Compute exact Q24 support interventions and check local orderings before rollouts."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

import numpy as np

import ticket_proof as base
from ticket_env import STOP,LIST,CREATE,GET,EDIT,RESOLVE,CLOSE,need,body,runtime
from ticket_fit import SEEDS,demonstrate
from ticket_match import fit,ticks,signature
from ticket_run import FIELDS,PANELS,evaluate

HERE = Path(__file__).resolve().parent


def feature(x):
    # Only the CREATE block can activate, including on multi-goal matrices.
    g = x[:,21].astype("<i8")+x[:,24]+x[:,25]-1
    return np.maximum(g,0)


def reader(w,delta=0):
    def read(x):
        values = ticks(x,w)
        return values if not delta else values+delta*feature(x)
    return read


def bounds(read):
    gaps = []
    for g,d,f in product((1,2),(False,True),(False,True)):
        x = base.local(g,failure=f)
        x[STOP,2] = x[LIST,11] = d
        need(feature(x).tolist()==[0,0,1],"one coefficient")
        s = read(x)
        gaps.append(int(max(s[STOP],s[LIST])-s[CREATE]))
    return {"before":gaps,"up":max(0,max(gaps)+1),"down":min(0,min(gaps)-1)}


def inspect(read):
    rows = []
    done = []
    stale = []
    for g in range(3):
        v = read(base.local(g,loaded=False))
        rows.append(["first",g,-1,1,0,LIST,base.margin(v,LIST)])
    for g,old,eq in base.types():
        j = base.next_required(g,old,eq)
        for f in (False,True):
            v = read(base.local(g,old,eq,failure=f))
            rows.append(["fresh",g,old,int(eq),int(f),j,base.margin(v,j)])
            if j==STOP:
                done.append(int(max(v[2:])))
            if j in (EDIT,RESOLVE,CLOSE):
                s = read(base.local(g,old,eq,dirty=True,failure=f))
                stale.append((g,old,int(eq),int(f),s))
    for g,o,e,f,v in stale:
        other = max(max(done),int(max(v[[STOP,CREATE,EDIT,RESOLVE,CLOSE]])))
        j = LIST if v[LIST]>=v[GET] else GET
        rows.append(["stale",g,o,e,f,j,int(v[j])-other])
    mins = [min((r for r in rows if r[0]==k),key=lambda r:r[-1])
            for k in ("first","fresh","stale")]
    bad = [r for r in rows if r[-1]<=0]
    return dict(worst=mins,bad=len(bad),strict=not bad)


def policies(models):
    return {name:(lambda x,read=read:int(read(x).argmax())) for name,read in models.items()}


def train(api):
    buckets = demonstrate(api)
    rows = [r for b in buckets for t in b for r in t]
    w,records,costs = fit(buckets)
    source = json.loads((HERE/"ticket_models.json").read_bytes())["64"]
    for loss in ("pair","point"):
        ref = source[loss][-1] if loss=="pair" else source[loss]
        for method in ("cg","solve"):
            need(signature(w[f"{loss}_linear_{method}_541"])==[ref],"same linear solution")
    for seed in SEEDS:
        need(signature(w[f"ce_train_adam_{seed}"])==source["bp"]["bp"+str(seed)],"original BP")
    models = {k:reader(v) for k,v in w.items()}
    diagnostic = {}
    parents = ["pair_linear_solve_541","point_linear_solve_541"]+[
        "ce_train_adam_"+str(seed) for seed in SEEDS]
    for p in parents:
        d = bounds(models[p])
        diagnostic[p] = d
        for sign in ("up","down"):
            changed = reader(w[p],d[sign])
            models[p+"_"+sign] = changed
            report = bounds(changed)
            need((max(report["before"])<0 if sign=="up" else min(report["before"])>0),
                 "strict direction")
        count = 0
        history = sha256()
        for x,j in rows:
            need(np.all(feature(x)==0),"unseen")
            original = models[p](x)
            history.update(original.tobytes())
            count += len(x)
            for sign in ("up","down"):
                need(np.array_equal(models[p+"_"+sign](x),original),"same training logits")
        diagnostic[p].update(train=count,logits=history.hexdigest())
    certified = {name:inspect(f) for name,f in models.items()}
    for p in parents:
        need([r[-1] for r in certified[p]["worst"]]==base.certificate(w[p])["min_ticks"],
             "same base test")
    return models,dict(train=records,interventions=diagnostic),certified,costs


def save(dest,name,value):
    with (dest/name).open("xb") as out:
        out.write(body(value)+b"\n")


def main(src,dest,mode):
    need(mode in ("lock","panel"),"mode")
    dest.mkdir(mode=0o700)
    api = runtime(src)
    models,trained,cert,costs = train(api)
    save(dest,"ticket_match_lock.json",trained)
    save(dest,"ticket_match_times.json",costs)
    save(dest,"ticket_match_cert.json",cert)
    if mode=="lock":
        return
    for name in ("ticket_match_lock.json","ticket_match_cert.json"):
        need((HERE/name).read_bytes()==(dest/name).read_bytes(),"locked inputs")
    for panel in ("long","retry","short","id"):
        results = evaluate(api,policies(models),panel)
        for k,v in results["students"].items():
            if cert[k]["strict"]:
                need(v["score"][1]==v["score"][0],"certificate contradicted")
        save(dest,f"ticket_match_{panel}.json",results)
        print(panel,[(name,v["score"][1]) for name,v in results["students"].items()],flush=True)


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]),sys.argv[3])
