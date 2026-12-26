import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def aggregate(new,old,which):
    rows = new["rows"][which]
    totals = dict(zip(new["fields"],map(sum,zip(*rows,strict=True)),strict=True))
    totals["peak_optional"] = max(r[-1] for r in rows)
    results = []
    for r,p in zip(rows,old["rows"][which],strict=True):
        actual = dict(zip(old["fields"],p["values"]["all"],strict=True))
        gate = dict(zip(old["fields"],p["values"]["gate"],strict=True))
        remaining = 1000*actual["hit"]-actual["controls"]
        old_net = remaining-sum(r[6:10])
        minimum = remaining-sum(r[10:14])
        best = remaining-r[14]
        upper = remaining-r[16]
        increment = best-gate["net"]
        results.append([actual["hit"],old_net,minimum,best,upper,best-8*actual["messages"],
                        best-32*actual["messages"],increment,int(increment>0)])
    return totals,list(map(sum,zip(*results,strict=True))),min(r[-2] for r in results),max(r[-2] for r in results)


def display():
    prior = read("../direct_flight_links/results")
    current = read()
    for name in ("original","exchanged"):
        for which in (slice(0,1),slice(1)):
            print(name,which,*aggregate(current[name]["observed"],prior[name]["observed"],which))
    for k in ("time","time_repeat"):
        print(k,read(k)["total"])


if __name__=="__main__":
    display()
