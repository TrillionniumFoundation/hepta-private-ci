"""Rebuild the acceptance decision from per-method counters."""
from pathlib import Path
import json
from hashlib import sha256
from .archive import need
from .model import SEEDS


def report(root):
    def read(n):
        return json.loads((root/(n+".json")).read_bytes())
    test = read("test")
    lock = read("lock")
    ns = read("timing")["fit_ns"]
    need(test["fit"]==sha256((root/"lock.json").read_bytes()).hexdigest(),"training lock")
    for panel in test["groups"].values():
        need(set(panel["models"])==set(lock["trained"])==set(ns),"columns")
        need(sum(panel["by_class"])==panel["positions"],"population")
        for rec in panel["models"].values():
            need(rec["free"]["complete"]==rec["given"]["complete"],"first error")
            for v in rec.values():
                need(v["correct"]==sum(v["by_class"]) and v["hits"]==sum(v["by_class"][1:]),"class")
                need(v["correct"]-v["hits"]+v["false_call"]==panel["by_class"][0],"no action")
                need(0<=v["complete"]<=panel["episodes"] and v["hits"]+v["wrong_call"]<=panel["calls"],"rate")
    m = test["groups"]["primary"]["models"]
    def f(n):
        return m[n]["free"]
    summary = {}
    for seed in map(str,SEEDS):
        name = "joint8_"+seed
        z = f(name)
        gates = {}
        for prefix in ("plain8_","skip8_"):
            other = prefix+seed
            y = f(other)
            gates[prefix[:-1]] = dict(episodes=z["complete"]>y["complete"],
                                    call=z["hits"]>=y["hits"],false=z["false_call"]<=y["false_call"],
                                    faster=ns[name]<ns[other])
        gates["ablations"] = dict(linear=z["complete"]>f("linear41")["complete"],
                                  random=z["complete"]>f("random"+seed)["complete"])
        counts = [f("joint"+str(i)+"_"+seed)["complete"] for i in (1,2,4,8)]
        summary[seed] = dict(gates=gates,passes=all(all(v.values()) for v in gates.values()),
                             prefixes=counts,whole_delta_removal=f("retained_"+seed)["complete"]-counts[-1],
                             forced_minus_free=m[name]["given"]["correct"]-z["correct"])
    return dict(rows=summary,replace=all(r["passes"] for r in summary.values()))


if __name__=="__main__":
    print(json.dumps(report(Path(__file__).parent),indent=2,sort_keys=True))
