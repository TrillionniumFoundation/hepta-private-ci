import json
from fractions import Fraction as F
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def bounds(group):
    rows = group["arms"]
    low = max(F(x["lower"]) for x in rows.values())
    high = min(F(x["cost"]) for x in rows.values())
    if low>high:
        raise ValueError("invalid enclosure")
    return {name:((F(x["cost"])-high)/F(x["cost"]),(F(x["cost"])-low)/F(x["cost"]))
            for name,x in rows.items()}


def report():
    info = read("anchor_exact.json")
    clocks = read("anchor_cost_ns.json")
    comparisons = []
    for kind,group in info.items():
        for case in group["cases"]:
            q = bounds(case)
            arms = {}
            for name,(low,high) in q.items():
                tests = []
                for row in clocks[kind]:
                    it, = [z for z in row["data"] if z["reg"]==case["reg"]]
                    wall,cpu = it["ns"][name]
                    tests.append((wall,wall+row["common"][0],cpu,cpu+row["common"][1]))
                arms[name] = dict(best=str(low),worst=str(high),
                                  time_medians=list(map(median,zip(*tests))))
            comparisons.append(dict(feature=kind,reg=case["reg"],arms=arms))
    return comparisons


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
