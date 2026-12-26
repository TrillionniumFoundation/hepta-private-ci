import json
from statistics import mean,median

from .run import HERE
from .study import ARM,CONTROLS,IMAGES


def read(path):
    return json.loads((HERE/path).read_bytes())


def summary(cases,method):
    data = {}
    for name in ("shared","local"):
        scores = [p["scores"][method][name] for p in cases]
        data[name] = {k:mean(v[k] for v in scores) for k in scores[0]}
    details = [p["records"][method] for p in cases]
    data.update(drift=max(t["drift"] for t in details),empty=sum(any(t["empty"]) for t in details),
                probabilities=[mean(v) for v in zip(*(t["shared"] for t in details),strict=True)])
    return data


def clocks(clock,regime):
    info = [t for p in clock["panels"].values() for key,t in p["times"].items() if key.endswith("_"+regime)]
    data = {arm:[round(median(a)/1e3,4) for a in zip(*(r[arm] for r in info),strict=True)] for arm in IMAGES}
    for kind in ("c","python"):
        for i in (0,2):
            ratios = [t["hia"][i]/t[kind][i] for t in info]
            data[kind+"_"+str(i)] = [sum(v<1. for v in ratios),round(median(ratios),6),round(max(ratios),5)]
    return data


def main():
    data = read("results.json")
    panels = data["panels"]
    cases = list(panels.values())
    print("success",data["success"])
    for kind in cases[0]["scores"]:
        print(kind,summary(cases,kind))
    for k,v in panels.items():
        primary = v["scores"][ARM]
        evidence = v["records"][ARM]
        rates = [round(z,4) for z in evidence["shared"]]
        print(k,rates,[sum(w) for w in zip(*evidence["support"],strict=True)],primary["branch"],
              *[round(v["scores"][m]["shared"]["brier"],6) for m in (ARM,"last_event","first_task","hash_task")],
              round(primary["local"]["brier"],6),round(v["controls"]["guard"]["brier"],6),
              round(primary["shared"]["clean_brier"],6))
    for m in CONTROLS:
        rows = [p["compared"][m] for p in cases]
        print(m,sum(d["delta"]<0 for d in rows),sum(d["interval"][1]<0 for d in rows),
              min(d["delta"] for d in rows),max(d["delta"] for d in rows),max(d["interval"][1] for d in rows))
    for k in ("first","last","8","16","32","gpt","o4"):
        rows = [v for name,v in panels.items() if k in name.split("_")]
        print(k,*[round(summary(rows,m)["shared"]["brier"],6)
                  for m in (ARM,"last_event","first_task","hash_task")])
    for name in ("timing.json","timing_repeat.json"):
        c = read(name)
        print(name,c["total"],c["rebuild"],c["projection"],c["build"]["total"],c["build"]["tests"])
        print("stages",{k:round(sum(p[k][0] for p in c["panels"].values())/1.e6,3)
                       for k in ("prepare","train","rebuild","score")})
        for mode in ("task","event"):
            print(name,mode,clocks(c,mode))
        print("query",{k:round(median(p["query"][k]["query"][0] for p in c["panels"].values())/1e3,3)
                       for k in cases[0]["scores"]})


if __name__=="__main__":
    main()
