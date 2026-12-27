"""Recalculate branch observations from pinned public tables, with no promotion."""
from fractions import Fraction
from math import isclose, factorial
from pathlib import Path
import json
import statistics
import sys

from scan_steps import material,check


def routing(m):
    base,sdk = m["four_controls.json"],m["four_sdk_controls.json"]
    check(base["plans"]==sdk["plans"])
    for label,x in base["runs"].items():
        for k,part in x["domains"].items():
            if k not in sdk["runs"][label]:
                continue
            check(part["joint"][:3]==sdk["runs"][label][k])
            h = [r[1] for r in part["coverage"]]
            check(len(h)==16 and len(part["gains"])==32)
            check(all(h[a]+plus-minus==h[b] and (a&b)==a and (b-a).bit_count()==1
                      for a,b,plus,minus in part["gains"]))
    for i,q in enumerate(m["four_pairs.json"]):
        check(q["view"]==i)
        for label,x in base["runs"].items():
            check(x["audits"][i]["execution"]==q["times"][0][label])
    panel = base["runs"]["gold"]["domains"]["test"]
    cand = [v[1] for v in panel["coverage"]]
    a,b = m["circuit_choice.json"],m["circuit_sdk.json"]
    lock = m["circuit_choice_lock.json"]
    check(a["plans"]==b["plans"] and a["requests"]==b["requests"])
    out = {}
    for label,x in a["runs"].items():
        measures = x["measures"]
        check(x["bound"]["primary"][-1]==lock[label]["primary"]["route"])
        for name,v in measures.items():
            for split in ("groups","sizes"):
                rows = v[split]
                for k in ("good","net","weight"):
                    check(sum(w[k] for w in rows)==v[k])
                check(list(map(sum,zip(*(w["raw"] for w in rows))))==v["raw"])
            check(v["good"]*100-v["links"]*v["weight"]==v["net"])
            if name in b["runs"].get(label,{}):
                check(v["raw"][:3]==b["runs"][label][name])
        out[label] = {name:[v["raw"][1],v["good"],v["links"],v["net"]]
                      for name,v in measures.items() if name in ("dense","primary","shared")}
    return dict(frozen=out,first=[cand[-1],max(cand),panel["vote"][1]],
                decreases=sum(cand[b]<cand[a] for a,b,_,_ in panel["gains"]))


def edits(m):
    rank,cert,base = (m["residual_"+x+".json"] for x in ("rank","cert","edit"))
    request = {(g["task"],g["seed"],q["i"],q["j"]):q for g in base["groups"] for q in g["requests"]}
    check(len(request)==48)
    initial = {}
    for k,t in base["summary"].items():
        initial[k] = sum(q["methods"][k]["accepted"] for q in request.values())
        check(initial[k]==t["accepted"])
    bounds = []
    report = []
    check(not cert["unbounded_claim"] and len(cert["rows"])==12)
    for t in rank["summary"]:
        p = t["protect"]
        groups = [g for g in rank["groups"] if g["protect"]==p]
        for g in groups:
            row, = [v for v in cert["rows"] if v["protected"]==p
                    and (v["task"],v["seed"])==(g["task"],g["seed"])]
            check(g["raw"]["rank"]==(16 if p else 8))
            bound = Fraction(row["max_bound"])
            check(0<bound<1)
            bounds.append(bound)
            for r in g["requests"]:
                src = request[g["task"],g["seed"],r["i"],r["j"]]
                check(r["delta"]==src["change"] and r["s5"]>1 and r["s6"]<1e-10)
        trials = [r for g in groups for r in g["requests"]]
        check(len(trials)==48)
        stat = {}
        for k,u in t["methods"].items():
            rows = [r["scores"][k] for r in trials]
            check(all(len(set(x["other_indices"]))==len(x["other_indices"]) and
                      set(x["other_indices"])<=set(range(8)) for x in rows))
            check(all(len(x["other_indices"])==x["other_value_changes"] and
                      max(x["other_max_by_input"])==x["other_max"] for x in rows))
            count = [sum(x[flag] for x in rows) for flag in ("protected_set","same_task","other_value_changes")]
            check(count==[u["passed"],u["original"],u["changed"]])
            stat[k] = count+[sum(bool(x["other_indices"]) for x in rows)]
        report.append(stat)
    check(isclose(float(max(bounds)),cert["worst"]) and cert["tested_in_caps"]==cert["instances"]==96)
    cost = {}
    for row in m["residual_edit_cost.json"]:
        for k,times in row["ns"].items():
            check(len(times)==9)
            center = statistics.median(times[1:])
            check(center==row["median_ns"][k])
            cost[k] = cost.get(k,0)+center
    return dict(solves=initial,rank=report,worst=float(max(bounds)),clock_ns=cost)


def credit(m):
    data = m["group_complete_review.json"]
    out = {}
    for k,row in data.items():
        charge = row["billing"]
        verified = m["group_complete_check.json"][k]
        check(charge["unique"]+charge["completion"]==verified["scores"] and
              charge["completion"]==verified["previously_missing"])
        choice = row["against"]["R"]
        val = list(map(sum,zip(*choice["periods"])))
        check(val==choice["gain"] and sum(choice["groups"])==30)
        out[k] = [*val,row["changes"],charge["calls"],verified["scores"]]
    return out


def restore(m):
    matched = m["matched.json"]
    check(matched["fresh_seed"]==91523607)
    check(all(m[k+".json"]["e6"]==matched["e6"] for k in ("hidden","compare","certify")))
    result = {}
    for k,r in matched["metrics"]["fresh_far"]["synthetic"].items():
        check(r["n"]==12 and r["accepted"]==r["restored"]+r["false_accept"]-r["false_reject"])
        result[k] = [r["restored"],r["feasible"],r["calls"]["median"]]
    return result


def lease(m):
    panel,trial = m["wait4-mix.json"],m["wait4.json"]
    runs = trial["runs"]
    check(trial["wait4_observed"] and trial["medium"]=="tmpfs")
    c = {row["mask"]:row for row in panel["cases"]}
    check(set(c)==set(range(16)) and len(panel["factors"])==4 and panel["divisor"]==24)
    clocks = []
    for tag,mask in (("dense_native",0),("dense_leased",15)):
        row = runs[tag]
        yes = row["clocks"]["inclusion_due"]["within_six"]
        ready = row["clocks"]["inclusion_ready"]["within_six"]
        check(row["processed"]==row["offered"]==320 and c[mask]["measured"])
        check(row["span_ns"]==c[mask]["span_ns"] and
              row["offered"]-row["steps_from_due"]["within_six"]==c[mask]["late_steps"])
        check(yes==c[mask]["within_inclusion_due"] and ready==c[mask]["within_inclusion_ready"])
        usage = m[tag+"-usage.json"]
        check(row["rss"]["child"]==usage and not usage["exit"])
        clocks.append([row["span_ns"],row["confirmations"],yes,c[mask]["late_steps"],
                       usage["maximum_kib"],row["rss"]["maximum_observed_kib"]])
    for i,f in enumerate(panel["factors"]):
        for k,reported in panel["sum_marginals"][f].items():
            raw = sum(factorial(s.bit_count())*factorial(3-s.bit_count())*(c[s|(1<<i)][k]-c[s][k])
                      for s in c if not s&(1<<i))
            check(raw==reported)
    a = m["result.json"]
    check(not a["production"] and not a["measured_infinite_trace"])
    counts = {}
    for i in (0,1):
        table = [s["budgets"][i] for s in a["trials"]]
        for q in table:
            check(not q["qualification_made"])
            if q["repeated_min_ns"] is not None:
                check(q["repeated_min_ns"]>=max(q["cycle_average_min_ns"],q["finite_min_ns"]))
        counts[str(6+i*2)] = [len(table),sum(not r["misses"] for r in table),
                              sum(r["repeated_min_ns"] is not None for r in table)]
    return dict(clocks=clocks,periodic=counts)


def recalc(m):
    return dict(routing=routing(m),edits=edits(m),credit=credit(m),restore=restore(m),
                lease=lease(m),qualified=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"115")),sort_keys=True,separators=(",",":")))
