import json
from statistics import mean,median

from .run import HERE
from .study import BASE,CONTROLS,TRANSFER


def read(path):
    return json.loads((HERE/path).read_bytes())


def summary(panels):
    out = {}
    for k in (*BASE,*TRANSFER):
        scores = [p["scores"][k] for p in panels]
        out[k] = {name:mean(r[name] for r in scores) for name in scores[0]}
    return out


def ledger(case,method,first):
    bills = case["ledger"]
    if method=="plain":
        return bills[method]["paid"]
    fee = sum(bills.get(method,{}).values())
    if first and method in TRANSFER:
        fee += sum(bills["preload"].values())
    return fee


def steps(c,method,field):
    if method in BASE:
        return [c["steps"][method][field]]
    return [v[field] for k,v in c["steps"].items() if k.endswith("/"+method)]


def profile(panels,clock):
    costs = {}
    for arm in (*BASE,"affine","shift","guard","local_affine","preload","audit"):
        rows = [d for p in clock["panels"].values() for d in steps(p,arm,1)]
        costs[arm] = dict(median_ms=median(rows)/1e6,mean_ms=mean(rows)/1e6)
    diffs = []
    for name,entry in clock["panels"].items():
        for path in panels[name]["paths"]:
            a,b = [entry["steps"][path+"/"+m][1] for m in ("guard","affine")]
            diffs.append(a-b)
    rates = [224e9/x for x in diffs if x>0]
    trade = dict(costlier=len(rates),min_rate=min(rates,default=None),median_rate=median(rates) if rates else None,
                 max_rate=max(rates,default=None),cpu_delta_ms=median(diffs)/1e6)
    return costs,trade


def prices(panels,costs):
    r = summary(panels)
    output = {}
    for m in (*BASE,"shift","affine","guard","local_affine"):
        gain = r["local"]["brier"]-r[m]["brier"]
        rows = []
        for first in (False,True):
            fees = mean(ledger(q,m,first) for q in panels)
            cpu = costs[m]["mean_ms"]-costs["local"]["mean_ms"]
            if first and m in TRANSFER:
                cpu += costs["preload"]["mean_ms"]
            rows.append(dict(bytes=fees,cpu_ms=cpu,
                             per_point=[fees*.01/gain,cpu*.01/gain] if gain>0 else None))
        output[m] = rows
    return output


def main():
    data = read("results.json")
    entries = data["panels"]
    cases = list(entries.values())
    print("success",data["success"],data["allowance"])
    print("scores",summary(cases))
    records = [t for p in cases for t in p["certificates"].values()]
    print("guard",len(records),sum(r["accepted"] for r in records),
          sum(r["proposal"]<0 and not r["accepted"] for r in records),
          min(r["installed"] for r in records),max(r["installed"] for r in records),
          max(r["bound"] for r in records))
    for k,p in entries.items():
        print(k,sum(t["accepted"] for t in p["certificates"].values()),
              *[round(p["scores"][m]["brier"],7) for m in ("local","task","local_affine","guard","affine","plain","full")],
              round(p["scores"]["guard"]["clean_brier"],7))
    for m in CONTROLS:
        stats = [p["compared"][m] for p in cases]
        print(m,sum(t["delta"]<0 for t in stats),sum(t["interval"][1]<(1.e-4 if m=="affine" else 0.) for t in stats),
              min(t["delta"] for t in stats),max(t["delta"] for t in stats),max(t["interval"][1] for t in stats))
    for key in ("gpt","o4","first","last","8","16","32"):
        selected = [v for k,v in entries.items() if key in k.split("_")]
        values = summary(selected)
        print(key,*[round(values[m]["brier"],7) for m in ("local","task","local_affine","guard","affine")])
    for source in ("airline","retail"):
        for order in ("forward","reverse"):
            selection = [t for p in cases for k,t in p["paths"].items() if k.startswith(source) and k.endswith(order)]
            print(source,order,*[round(mean(v[k]["brier"] for v in selection),7) for k in TRANSFER])
    for name in ("timing.json","timing_repeat.json"):
        c = read(name)
        costs,trade = profile(entries,c)
        print(name,c["total"],c["rebuild"],c["extract"],trade)
        print("cost",{k:[round(v,5) for v in t.values()] for k,t in costs.items()})
        print("stages",{s:[round(sum(p[s][q] for p in c["panels"].values())/1.e6,4) for q in (0,1)]
                        for s in ("prepare","fit","evaluate")})
        print("price",{k:[None if x["per_point"] is None else [round(z,4) for z in x["per_point"]] for x in t]
                       for k,t in prices(cases,costs).items()})


if __name__=="__main__":
    main()
