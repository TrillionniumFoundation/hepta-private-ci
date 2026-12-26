"""Separate event identity, achievable coverage and per-tariff net."""
import json
from .run import HERE,FIXED,CUBE
from .bounds import SHIFTS,OBJECTIVES,score,combine


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def detail(records):
    return totals([*score(r[:4]),*r[1:4]] for r in records)


def report_group(panels,fixed,cube):
    trials = [[combine(p["trials"][m]) for p in panels] for m in SHIFTS]
    result = {str(m):detail(rows) for m,rows in enumerate(trials)}
    common = [max(result[str(m)][j] for m in SHIFTS) for j in range(4)]
    constant = totals([[max(score(trials[m][i])[j] for m in SHIFTS)
                       for j in range(4)] for i in range(len(panels))])
    daily = [detail(combine(p["daily"][j]) for p in panels)[j] for j in range(4)]
    result.update(common=common,constant=constant,daily=daily)
    result["rotation"] = detail(combine(p["rotation"]) for p in panels)
    result["slot"] = detail(combine(p["slot"]) for p in panels)
    result["local"] = detail(p["methods"]["local"]["records"][-1] for p in fixed)
    result["learn2"] = detail(p["methods"]["learn2"]["records"][-1] for p in cube)
    result["gate"] = detail(p["methods"]["gate"]["records"][-1] for p in cube)
    result["possible"] = sum(p["union"].bit_count() for p in panels)
    result["eligible"] = sum(len(p["events"]) for p in panels)
    result["changes"] = sum(len(p["choices"]) for p in panels)
    result["lost"] = [[i,e,k] for i,p in enumerate(panels)
                      for bit,(e,k) in enumerate(p["events"]) if not p["union"]>>bit&1]
    result["missed_history"] = sum((q["methods"]["learn2"]["records"][-1][0]&~p["union"]).bit_count()
                                   for p,q in zip(panels,cube,strict=True))
    result["gained_history"] = sum((p["union"]&~q["methods"]["learn2"]["records"][-1][0]).bit_count()
                                   for p,q in zip(panels,cube,strict=True))
    q = result["rotation"][6]
    maximum = result["eligible"]
    result["cheap_bound"] = [maximum*(1000-18-5*c)-12*q for c in (0,8,32)]
    result["max_for_gate_win"] = [
        (maximum*(1000-18-5*c)-result["gate"][j]-1)//12 for j,c in enumerate((0,8,32),1)]
    return result


def report():
    data = [json.loads((d/"results.json").read_bytes()) for d in (HERE,FIXED,CUBE)]
    for role in ("original","exchanged"):
        for start,end in ((0,1),(1,17)):
            print(role,start,report_group(*(p[role]["observed"]["panels"][start:end] for p in data)))


if __name__=="__main__":
    report()
