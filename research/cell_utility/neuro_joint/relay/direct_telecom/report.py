from statistics import mean

from .freeze import ARMS,CONTROLS,PRIMARY,read


def summarize(adaptation):
    measures = {}
    for k in ARMS:
        record = adaptation[k]
        steps = record["waves"]
        intended = [w for w in steps if w["train"]<0]
        measures[k] = dict(all=record["all"],later=record["later"],
                           fees=sum(w["fee"] for w in steps),last=steps[-1]["fee"],
                           accepted=len(intended),used=sum(not w["unused"] for w in intended),
                           margin=min(w["nominal"]-w["fee"] for w in steps))
    return measures


def fmt(record):
    return "/".join(f"{record[m]:.7f}" for m in ("brier","hit"))


def main(data):
    print("success",data["success"],"match",data["match"])
    for k,v in data["fixed"].items():
        print(k,data["metadata"][k])
        print("population",v["description"],v["rate"],v["constant"])
        print("dropped",max(z["overlap"]["ignored_episodes"] for z in v["paths"].values()))
        print("averages",*[fmt(v["overall"][k]) for k in ARMS])
        for name,t in v["paths"].items():
            print(name,*[round(t["metrics"][m]["brier"],7) for m in ARMS])
        for c in CONTROLS:
            print(c,v["contrasts"][c])
    groups = []
    for name,q in data["updated"].items():
        if "failure" in q:
            print(name,q["failure"])
            continue
        for order,v in q.items():
            r = summarize(v)
            print(name,order,*[fmt(r[k]["later"]) for k in ARMS])
            print("fee",*[r[k]["fees"] for k in ARMS],"terminal",*[r[k]["last"] for k in ARMS])
            print("used",*[r[k]["used"] for k in ARMS],"accepted",*[r[k]["accepted"] for k in ARMS])
            groups.append(r)
    if groups:
        for subset in ("all","later"):
            print(subset,*[fmt({m:mean(v[k][subset][m] for v in groups) for m in ("brier","hit")}) for k in ARMS])
    for name in ("timing.json","timing_repeat.json"):
        print(name,{k:v for k,v in read(name).items() if k!="details"})


if __name__=="__main__":
    main(read("results.json"))
