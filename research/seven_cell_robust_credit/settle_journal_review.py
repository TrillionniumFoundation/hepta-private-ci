"""Verify benchmark accounting and compare per-panel and process-inclusive durations."""
import json
from math import ceil

from fremont_reference import YEARS,recorded
from scale_audit import check
from settle_observed_check import canonical


def check_machine(host,proof,rounds):
    schedule = "GJJG" if host=="rog" else "JGGJ"
    check("".join(r["method"] for r in rounds)==schedule)
    calendar = list(map(str,YEARS))
    check(sorted(proof)==calendar)
    goal = [0]*4
    for y in calendar:
        p = proof[y]
        for field in ("requests","reply","seen","pin"):
            check(canonical(p[field]))
        v = p["counts"]
        check(len(v)==4 and all(type(x)==int for x in v))
        n,h,r,c = v
        check(n==80 and 0<=r<=40 and r%5==0 and 0<=h<=80 and c>=r*20)
        goal = [a+b for a,b in zip(goal,v,strict=True)]
    summary = {}
    for method in "GJ":
        panels,wall,load,pre,audit = [],[],[],[],[]
        per_year = {}
        for t in rounds:
            if t["method"]!=method:
                continue
            check(sorted(t["years"])==calendar)
            for y in calendar:
                v = t["years"][y]
                observations = v["panels_ns"]
                check(len(observations)==8 and sum(observations)<v["wall_ns"])
                check(all(type(x)==int and x>0 for x in [*observations,v["wall_ns"],v["cpu_us"],
                                                         v["preparation_ns"],v["audit_ns"]]))
                panels.extend(observations)
                wall.append(v["wall_ns"])
                load.append(v["cpu_us"])
                pre.append(v["preparation_ns"])
                audit.append(v["audit_ns"])
                per_year[y] = per_year.get(y,0)+v["wall_ns"]
        check(len(panels)==192 and len(wall)==24)
        quantiles = {p:sorted(panels)[ceil(len(panels)*p/100)-1] for p in (50,90,95,99,100)}
        summary[method] = dict(panel_ns=sum(panels),wall_ns=sum(wall),cpu_us=sum(load),
                               quantiles_ns=quantiles,preparation_ns=sum(pre),audit_ns=sum(audit),
                               year_ns=per_year,counts=[2*x for x in goal])
    wins = sum(summary["G"]["year_ns"][y]>summary["J"]["year_ns"][y] for y in calendar)
    improved = all(summary["G"][k]>summary["J"][k] for k in ("panel_ns","wall_ns"))
    return dict(comparison=summary,faster_years=wins,met=improved)


def report():
    runs = {t:recorded("settle_journal_"+t+".json") for t in ("rog","pocket")}
    check(runs["rog"]["proof"]==runs["pocket"]["proof"]==recorded("settle_group_rog.json")["proof"])
    check(all(k==r["host"] for k,r in runs.items()))
    summary = {k:check_machine(**r) for k,r in runs.items()}
    return dict(hosts=summary,both=all(q["met"] for q in summary.values()))


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
