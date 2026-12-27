from statistics import median
import json
from .run import HERE,root,check,lock


def read():
    records = json.loads((HERE/"results.json").read_bytes())
    check(records["source"]==lock(),"sources")
    trials = []
    for name in ("clock.json","clock_repeat.json"):
        clock = json.loads((HERE/name).read_bytes())
        check(clock["parent"]==root(records) and clock["reverse"]==bool(trials),"clock")
        trials.append(clock)
    return records,trials


def summary(trials):
    groups = {}
    for key in trials[0]["measure"]["trials"]:
        series = [t["measure"]["trials"][key] for t in trials]
        output = groups[key] = {}
        for name in ("empty","c","hia"):
            values = [[v/g["rows"] for v in row] for g in series for row in g["ns"][name]]
            output[name] = [median(u) for u in zip(*values,strict=True)]
    return groups


if __name__=="__main__":
    records,trials = read()
    print(records["records"])
    for t in trials:
        print(t["build"],t["construction"],t["measure"]["setup"])
    print(summary(trials))
