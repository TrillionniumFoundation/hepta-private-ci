"""Pair previously verified image outputs with the low-rank regression."""
import json
from math import fsum

from image_verify import SEEDS,PAIRS,REPLAY,read,digest,check_pair,need
from temporal_verify import DATA,mean

PLAN = "48c546834b1ec4276096be962e3cb53463e1eb2b"
RUN = "3f016f24caf9e37a657e05c2af0dda40ac4f753de685a1a8e5b28889cca23979"


def audit():
    r = read("rank.json",RUN)
    t = read("temporal.json",DATA)
    prev = read("image_pairs.json",PAIRS)
    need(r["plan"]==PLAN and r["replay"]==REPLAY and r["temporal"]==DATA and
         r["pairs"]==PAIRS and not r["settlement"] and not r["production"])
    for k,h in r["sources"].items():
        need(digest(k)==h)
    diffs = []
    arms = {"last":128,"four":512,"all":3584}
    cases = []
    prepared = []
    for s,v,b in zip(SEEDS,r["rows"],t["rows"],strict=True):
        name = "image_"+str(s)+".json"
        old = read(name,prev["files"][name])
        need(v["seed"]==s==b["seed"] and v["index"]==old["training_index"]==b["training_index"]
             and v["distinct"]==old["distinct"] and min(v["index_ns"],v["observe_ns"],v["extract_ns"])>0)
        q = v["arms"]
        d = {}
        for k,w in arms.items():
            a = q[k]
            need(a["width"]==w and a["param"]==64*(w+784) and a["stats"]==2*w+784 and
                 a["fit_ns"]>a["pack"]>0 and a["predict_ns"]>0 and len(a["code"])==5)
            need(len(a["bands"])==4 and abs(mean(a["bands"])-a["mse"])<1.e-12 and
                 all(abs(x-mean(a["bands"][2*i:2*i+2]))<1.e-12 for i,x in enumerate(a["halves"])))
            need([x[0] for x in a["prepared"]]==[50,100] and
                 0<a["prepared"][0][1]<=a["prepared"][1][1]==v["distinct"] and
                 all(0<=x[2]<1.e-11 and min(x[3:])>0 for x in a["prepared"]))
            need([x[:2] for x in a["cases"]]==[[n,p] for n in [50,100] for p in [1.e-6,1.e-4,1.e-2,1.]])
            need(a["winner"]==min(range(8),key=lambda j:a["cases"][j][2]) and
                 all(0<x[2]<=1 and 0<=x[3]<1.e-6 and 0<=x[4]<1.e-11 and x[5]>0 and
                     0<=x[6]<1.e-6 and x[7]>0 for x in a["cases"]))
            prepared += a["prepared"]
            cases += a["cases"]
            d[k+"_gain"] = b["profiles"][k]["mse"]-a["mse"]
            if k!="last":
                d[k+"_tail_gain"] = q["last"]["bands"][-1]-a["bands"][-1]
        for k in "EG":
            d["all_over_"+k] = next(x["mse"] for x in old["rows"] if x["key"]==k)-q["all"]["mse"]
        for k,val in d.items():
            check_pair(v["paired"][k],val)
        if s!=2953:
            diffs.append(d)
    agg = {}
    for k in r["joint"]:
        delta = [x[k] for x in diffs]
        check_pair(r["joint"][k],mean(delta))
        agg[k] = dict(per_seed=delta,all_positive=min(delta)>0,**r["joint"][k])
    base = r["rows"][1:]
    shared = {k:mean([v[k] for v in base]) for k in ("index_ns","extract_ns","observe_ns")}
    summary = {}
    for k in arms:
        rows = [v["arms"][k] for v in base]
        top = {key:mean([x[key] for x in rows]) for key in ("mse","fit_ns","predict_ns")}
        summary[k] = dict(**top,selections=[x["cases"][x["winner"]][:2] for x in rows],
            bands=[mean(z) for z in zip(*(x["bands"] for x in rows),strict=True)])
    return dict(plan=PLAN,run=RUN,shared=shared,cases=len(cases),arms=summary,comparisons=agg,
        max_error=[max(x[2] for x in prepared)]+[max(x[j] for x in cases) for j in (3,4,6)],
        production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
