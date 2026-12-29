"""Recheck all temporal contrasts without loading private images."""
from math import fsum
import json

from image_verify import PAIRS,REPLAY,digest,need,read,check_pair,SEEDS

PLAN = "aaf5d0b6c865744a6cfbdc95bb1bae20a4d3b488"
DATA = "dce1837d5269258a1c566b994e6f699e82e2b293b40c87d277f99722864b84d6"
ARMS = ("last","four","all","block")


def mean(v):
    return fsum(v)/len(v)


def contrast(r):
    a,b = r["last"],r["four"]
    return [a["mse"]-b["mse"],*(x-y for x,y in zip(a["halves"],b["halves"],strict=True)),
            *(x-y for x,y in zip(a["bands"],b["bands"],strict=True))]


def audit():
    data = read("temporal.json",DATA)
    old = read("image_pairs.json",PAIRS)
    need(data["plan"]==PLAN and data["previous"]==PAIRS and data["replay"]==REPLAY)
    for k,h in data["sources"].items():
        need(digest(k)==h)
    costs = ((128,8192),(512,32768),(3584,229376),(512,8192))
    for s,row in zip(SEEDS,data["rows"],strict=True):
        name = "image_"+str(s)+".json"
        prior = read(name,old["files"][name])
        need(row["seed"]==s and row["step_error"]<=2.e-5 and
             row["training_index"]==prior["training_index"] and row["shared_extract_ns"]>0)
        scores = row["profiles"]
        for k,a in zip(("frozen","pixel","pca"),"CEG",strict=True):
            need(scores[k]["mse"]==next(x["mse"] for x in prior["rows"] if x["key"]==a))
        for k,(width,cost) in zip(ARMS,costs,strict=True):
            r = scores[k]
            need(r["width"]==width and r["transmitted_f32"]==4*width
                 and r["projection_products"]==cost and min(r["projection_ns"],r["fit_ns"])>0)
            need([(z["step"],z["rate"]) for z in r["cases"]]==
                 [(n,a) for n in (50,100) for a in (1.e-6,1.e-4,1.e-2,1.)])
            need(max(z["residual"] for z in r["cases"])<1.e-8 and
                 min(r["cases"],key=lambda z:z["mse"])==r["selected"])
            need(abs(r["mse"]-mean(r["bands"]))<2.e-12 and len(r["bands"])==4)
            for i,v in enumerate(r["halves"]):
                need(abs(mean(r["bands"][2*i:2*i+2])-v)<2.e-12)
            need([(v["kind"],v["segment"]) for v in r["interventions"]]==
                 [(z,j) for z in ("mean","swap") for j in range(4)])
            for t in r["interventions"]:
                need(0<=t["mse"]<=1 and -1<=t["local_delta"]<=1 and
                     0<=t["output_ms"]<=1 and t["state_ms"]>=0)
    new = [r["profiles"] for r in data["rows"][1:]]
    delta = [contrast(v) for v in new]
    for r,v in zip(data["pairs"],zip(*delta,strict=True),strict=True):
        need(r["won"]+r["lost"]<=256)
        check_pair(dict(wins=r["won"],losses=r["lost"],ties=256-r["won"]-r["lost"],
                        deleted=r["deleted"],mean=r["mean"]),mean(v))
    stats = {}
    for k in ARMS:
        r = [p[k] for p in new]
        info = {m:mean([a[m] for a in r]) for m in ("mse","projection_ns","fit_ns")}
        for field in ("bands","halves"):
            info[field] = [mean(v) for v in zip(*(x[field] for x in r),strict=True)]
        info["effects"] = {f:[mean([a["interventions"][i][f] for a in r])
                          for i in range(8)] for f in ("output_ms","state_ms","local_delta")}
        stats[k] = info
    return dict(plan=PLAN,data=DATA,step_error=max(x["step_error"] for x in data["rows"]),
                mean=stats,paired=delta,primary=all(d[0]>0 and d[1]>0 for d in delta),
                shared_ns=mean([x["shared_extract_ns"] for x in data["rows"][1:]]),
                settlement=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
