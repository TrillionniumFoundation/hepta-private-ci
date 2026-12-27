from statistics import median
from fractions import Fraction as F
from .run import HERE,json,root,lock,check


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"sources")
    clocks = []
    for name in ("clock.json","clock_repeat.json"):
        row = json.loads((HERE/name).read_bytes())
        check(row["parent"]==root(v) and row["reverse"]==bool(clocks),"parent")
        clocks.append(row)
    return v,clocks


def summary(records,trials,n):
    entry = records["records"][n]
    calls = entry["operations"]
    result = {}
    for name in ("empty","c","hia"):
        arms = [c["cases"][n] for c in trials]
        series = [pair for a in arms for pair in a["driver"]["times"][name]]
        wall,cpu = [median(col)/calls for col in zip(*series,strict=True)]
        report = result[name] = dict(wall=wall,cpu=cpu)
        if name=="empty":
            continue
        report["unit_cpu"] = float(F(entry["prices"]["net"]))*1e6/(cpu*int(n))
        runs = [r for a in arms for r in a["wire"][name]]
        for key in ("startup","turns","close","preparation"):
            report[key] = median(r[key][0] for r in runs)/1e6
        report["total"] = median(sum(r[k][0] for k in ("startup","turns","close")) for r in runs)/1e6
        report["ipc_cpu"] = median(sum(r[k][1] for k in ("startup","turns","close"))+
                                   r["child_cpu"] for r in runs)/1e6
    return result


if __name__=="__main__":
    v,clocks = read()
    for t in clocks:
        print(t["build"])
    for n,d in v["records"].items():
        print(n,{k:x for k,x in d.items() if k not in ("widths","prices","inputs","responses")})
        print({k:float(F(x)) for k,x in d["prices"].items()})
        print(summary(v,clocks,n))
