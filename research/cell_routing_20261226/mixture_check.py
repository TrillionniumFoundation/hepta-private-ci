"""Reconcile every panel and recompute the integer conclusion from the planes."""
import json
from math import fsum,isfinite
from pathlib import Path

from chapter_replication import check,digest,SEEDS,HERE
from mixture_extra import FIT,UNSEEN,PLAN,STREAMS
from mixture_fit import EXTRA,REFS
from mixture_score import FROZEN,params,ALL,WEIGHTS,METHODS,PRIMARY,select
from mixture_plane import proportional,SCALE,TERMS,L2,U2

SCORES = "d5bbc361c0050a318e79314172b5866b832ff8b640655ffdffc30917344ba908"
PLANES = "c124be2bc4eee99ec44e8dd1ca8c6cac4ff67a1bf0225380bb9fd91ea06b9c9e"


def read(name,h):
    check(digest(HERE/name)==h,name)
    return json.loads((HERE/name).read_bytes())


def audit():
    a = read("prefix_streams.json",STREAMS)
    b = read("mixture_inputs.json",EXTRA)
    fixed = params(HERE/"mixture_fit.json")
    test = read("mixture_score.json",SCORES)
    planes = read("mixture_plane.json",PLANES)
    check(test["plan"]==planes["plan"]==b["plan"]==PLAN and
          test["freeze"]==FROZEN and test["weights"]==planes["fit"]==WEIGHTS and
          test["script"]==digest(HERE/"mixture_score.py") and
          planes["script"]==digest(HERE/"mixture_plane.py") and
          planes["scale"]==SCALE and planes["terms"]==TERMS and planes["log2"]==[L2,U2],
          "source")
    inputs = {(r["seed"],r["key"]):r for r in a["rows"]+b["rows"]}
    check(len(inputs)==len(test["rows"])==60,"panels")
    table = {}
    for r,key in zip(test["rows"],[(s,k) for s in SEEDS for k in ALL],strict=True):
        src = inputs[key]
        check(key==(r["seed"],r["key"]) and r["inputs"]==src["values"] and
              r["targets"]==src["targets"] and r["header"]==select(key[1]),"frame")
        check(len(r["ref"])==len(REFS) and len(r["loss"])==len(METHODS) and
              all(isfinite(v) and v>0 for v in r["ref"]+r["loss"]) and
              r["all"]==[v<min(r["ref"]) for v in r["loss"]],"score")
        if key[1] in UNSEEN:
            check(r["loss"][0]==r["loss"][2],"fallback")
        table[key] = r
    max_gap = 0.
    evals,times = [],[]
    for c in fixed["cases"]:
        s = c["seed"]
        for j,k in enumerate(FIT):
            r = table[s,k]
            check(c["reference"][j]==r["ref"] and c["targets"][j]==r["targets"] and
                  c["inputs"][j]==r["inputs"],"training")
        for method in ("max","mean",*FIT):
            info = c["models"][method]
            keys = FIT if method in ("max","mean") else (method,)
            j = 0 if method=="max" else 1 if method=="mean" else 2
            losses = [table[s,k]["loss"][j]-min(table[s,k]["ref"]) for k in keys]
            ub = fsum(losses)/len(keys) if method=="mean" else max(losses)
            check(abs(ub-info["upper"])<1.e-10 and
                  abs(ub-info["lower"]-info["gap"])<1.e-10 and
                  info["resolved"]==(info["gap"]<=1.e-4),"fit replay")
            for v,n in ((info["w"],7),(info["dual"],len(keys))):
                check(len(v)==n and min(v)>=0 and abs(fsum(v)-1)<1.e-12,"simplex")
            check(1<=info["query"]<=info["evaluations"]<=160 and
                  info["visits"]==info["evaluations"]*sum(table[s,k]["targets"] for k in keys),
                  "budget")
            max_gap = max(max_gap,info["gap"])
            times.append(info["ns"])
            evals.append(info["evaluations"])
    bounds = {}
    for r,(s,tag) in zip(planes["reports"],[(s,t) for s in SEEDS for t in ("fit","test")],
                         strict=True):
        c = fixed["cases"][SEEDS.index(s)]["models"]["max"]
        check((r["seed"],r["group"])==(s,tag) and r["anchor"]==proportional(c["w"]) and
              r["weights"]==proportional(c["dual"]),"fixed witness")
        keys = FIT if tag=="fit" else PRIMARY
        combined = [0]*7
        for j,k in enumerate(keys):
            x = r["rows"][j]
            v = table[s,k]
            check(x["key"]==k and x["input"]==v["inputs"] and x["n"]==v["targets"] and
                  len(x["values"])==7 and all(type(z) is int for z in x["values"]),"plane")
            for i,y in enumerate(x["values"]):
                combined[i] += y*r["weights"][j]
        combined = [v//sum(r["weights"]) for v in combined]
        lower = min(combined)
        check(len(r["rows"])==len(keys) and r["coefficients"]==combined and
              r["lower"]==lower and r["strict_conflict"]==(lower>0),"integer bound")
        if tag=="fit":
            check(abs(lower/SCALE-c["lower"])<1.e-9,"agreement")
        bounds[str(s)+"_"+tag] = lower/SCALE
    panels = {}
    for k in ALL:
        rows = [table[s,k] for s in SEEDS[1:]]
        panels[k] = [round(fsum(r["loss"][i]-min(r["ref"]) for r in rows)/3,8)
                     for i in range(3)]
    counts = {}
    for name,keys in (("fit",FIT),("test",PRIMARY),("additional",UNSEEN),("carry",("carry",))):
        counts[name] = {}
        for j,m in enumerate(METHODS):
            failed = [[s,k] for s in SEEDS[1:] for k in keys if not table[s,k]["all"][j]]
            counts[name][m] = dict(wins=3*len(keys)-len(failed),n=3*len(keys),failed=failed,
                                   original=sum(table[SEEDS[0],k]["all"][j] for k in keys))
    return dict(plan=PLAN,fit=WEIGHTS,score=SCORES,planes=PLANES,methods=METHODS,
          counts=counts,bounds=bounds,mean_excess=panels,queries=[min(evals),max(evals)],
          fits=len(evals),max_gap=max_gap,ns=sum(times),evaluation_ns=test["elapsed_ns"],
          production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
