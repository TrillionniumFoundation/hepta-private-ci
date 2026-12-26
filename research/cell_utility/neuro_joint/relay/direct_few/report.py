from collections import defaultdict
import json
from statistics import mean,median

from .run import HERE
from .study import BUDGETS,TRANSFER


METHODS = ("constant","event","task","frozen","flipped","shift","affine","history","full","plain")


def read(name):
    return json.loads((HERE/name).read_bytes())


def split(data,n=None):
    return [v for k,v in data["panels"].items() if n is None or k.endswith("_"+str(n))]


def totals(rows):
    return {m:{stat:mean(r["scores"][m][stat] for r in rows) for stat in ("brier","hit","calls")}
            for m in METHODS if all(m in r["scores"] for r in rows)}


def profile(clock):
    stages = defaultdict(list)
    for p in clock["panels"].values():
        for k,v in p["details"].items():
            stages[k.split("/")[-1]].append(v)
    return {k:[round(median(t)/1e6,4) for t in zip(*v,strict=True)] for k,v in stages.items()}


def main(data):
    print(data["success"],METHODS)
    for k,v in data["panels"].items():
        s = v["split"]
        print(k,s["used"],s["available"],s["evaluation"]["ignored_episodes"],
              *[f"{v['scores'][a]['brier']:.6f}" if a in v["scores"] else "-" for a in METHODS])
        print(k,"credit",v["plain"],s["owner"],"rates",round(s["rate"],6),round(s["query_rate"],6))
        print(k,*[(m,round(offer["delta"],6),*[round(z,6) for z in offer["interval"]])
                  for m,offer in v["contrasts"].items()])
    for n in (*BUDGETS,None):
        rows = split(data,n)
        print(n,{k:[round(z,6) for z in w.values()] for k,w in totals(rows).items()})
        print("fees",{k:sorted(sum(v["ledger"][k].values()) for v in rows) for k in rows[0]["ledger"]})
    for m in METHODS:
        diffs = [p["scores"]["shift"]["brier"]-p["scores"][m]["brier"] for p in split(data) if m in p["scores"]]
        upper = [p["contrasts"][m]["interval"][1] for p in split(data) if m in p["contrasts"]]
        if diffs:
            print(m,len(diffs),sum(t<0 for t in diffs),round(min(diffs),6),round(max(diffs),6),
                  sum(t<0 for t in upper) if upper else "-")
    for domain in ("airline","retail"):
        for order in ("forward","reverse"):
            records = [v for p in split(data) for k,v in p["detail"].items() if k.startswith(domain) and k.endswith(order)]
            print(domain,order,*[round(mean(v[k]["brier"] for v in records),6) for k in TRANSFER])
    for name in ("timing.json","timing_repeat.json"):
        c = read(name)
        print(name,[c[k] for k in ("total","rebuild","projection")],profile(c))


if __name__=="__main__":
    main(read("results.json"))
