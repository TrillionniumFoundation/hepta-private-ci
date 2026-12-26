"""Audit recorded confusion counts, dev choices and single-thread durations."""
from fractions import Fraction as F
import json
import sys
from .changes1115 import HERE,git,need


def inspect(q,runs):
    value = {}
    for k,d in q["methods"].items():
        for part in ["all","seen","unseen"]:
            t = d[part]
            p,n = t["positive"],t["n"]-t["positive"]
            need(t["hit"]+t["miss"]==p and t["skip"]+t["false_call"]==n)
            v = (F(t["hit"],p)+F(t["skip"],n))/2
            need(abs(v-t["balanced"])<1e-12)
            if part=="all":
                need((p,n)==(13239,29058))
                value[k] = v
        for c in ["hit","miss","skip","false_call"]:
            need(d["all"][c]==d["seen"][c]+d["unseen"][c])
    for k,row in q["direct_minus"].items():
        diff = value["direct"]-value[k]
        need(abs(diff-row["delta"])<1e-12)
        def count(name):
            return q["methods"][name]["dialogues"]["perfect"]
        need(row["now_perfect"]-row["lost_perfect"]==count("direct")-count(k))
    times = []
    for run in runs:
        need(run["methods"]==runs[0]["methods"])
        a,b = [run["methods"][m] for m in ["direct","coefficients"]]
        need(a["common_loss"]<=b["common_loss"])
        def score(r):
            return F(r["numerator"],r["denominator"])
        need(score(a)>=score(b)==max(map(score,b["stages"])))
        ns = run["ns"]
        tt = ns["coefficients"]["through"]
        need(len(tt)==len(b["stages"]) and all(x<y for x,y in zip(tt,tt[1:])))
        need(b["stages"][-1]["step"]==b["step"]==128)
        d = ns["direct"]["total"]
        need(d>=sum(v for k,v in ns["direct"].items() if k!="total"))
        times.append(dict(warm=str(F(tt[-1],d)),cold=str(F(tt[-1],d+ns["build"])),
                          through64_cold=str(F(tt[-2],d+ns["build"]))))
        need(b["stages"][-2]["step"]==64)
    return dict(balanced={k:str(v) for k,v in value.items()},speedup=times,
                delta=str(value["direct"]-value["coefficients"]))


def main(repo):
    head = json.loads((HERE/"changes1445_refs.json").read_bytes())["hepta"]["b23d1738"][1]
    def get(name):
        return json.loads(git(repo,"show",head+":research/cell_routing_20261226/quadratic_"+name+".json"))
    return inspect(get("results"),[get(x) for x in ["fit1","fit2"]])


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1]),sort_keys=True,indent=2))
