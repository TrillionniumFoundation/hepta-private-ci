"""Reconcile the faster implementation with the same test outcomes and later release evidence."""
import json
from pathlib import Path
from statistics import median
import sys
from scan_steps import HERE,check,material


def timing(m):
    old = json.loads((HERE/"review130.json").read_bytes())["action"]
    trials = m["action_transfer/factored_time.json"]["fit"]
    metrics = m["action_transfer/factored.json"]
    oracle = m["action_transfer/oracle.json"]
    check(oracle["exposed"] is True)
    summary = {}
    for seed in ("41","83","127"):
        obs = trials[seed]
        for j in range(4):
            check(sorted(o[j][0] for o in obs.values())==list(range(6)))
        ms = {k:median(r[1] for r in records[1:])/1e6 for k,records in obs.items()}
        a = metrics[seed]
        for r in a.values():
            check(r["passes"] and not any(r["test_changed"]) and not r["train_different"])
        cost = [sum(a[k]["bytes"].values()) for k in ("original","block")]
        check(ms["block"]<min(ms["skip"],ms["plain"]))
        q = oracle["rows"]["joint8_"+seed]
        pts = [q["original"],q["single"]["scores"]["complete"],q["pair"]["scores"]["complete"]]
        check(old[seed]["joint8"][0]==pts[0]<=pts[1]<=pts[2]<old[seed]["plain8"][0])
        summary[seed] = dict(ms={k:round(v,3) for k,v in ms.items()},load=cost,correct=pts,
                             speed=round(ms["original"]/ms["block"],3))
    return summary


def compare(m):
    rank = m["direct_compose_rank/results.json"]["domains"]
    prune = m["direct_compose_prune/results.json"]["domains"]
    summary = {}
    for name in ("airline","retail"):
        a = rank[name]["verified"]["success"]
        b = prune[name]["panels"]
        for method,panel in b.items():
            row = panel["all"]
            check(row["score"]==a[method] and not row["duplicate/extra"])
            for k in ("adjacent","first","last","clean"):
                check(row[k+"/score"]==row["score"] and not row[k+"/wins"] and not row[k+"/losses"])
        summary[name] = [a[k] for k in ("prior","local_normal","state_normal","both")]
    rotation = m["cell_routing_20261226/open_rotate_q.json"]
    for mode in ("named","neutral"):
        records = rotation["runs"][mode]["rotation"]
        check(all(sum(v["first"])==142 for v in records))
        summary[mode] = [r["first"][4] for r in records]
    tests = m["student_teacher_crossinformation/audit.json"]["witnesses"]
    for name,cases in tests.items():
        check(all((k["single_control"] in k["all_single_controls"] if k["all_single_controls"]
                   else k["single_control"] is None) for k in cases.values()))
    years = m["seven_cell_robust_credit/fremont_join.json"]
    check(set(years)=={"fremont"+str(i) for i in range(2013,2025)} and len(set(years.values()))==12)
    return summary


def release(m):
    p = m["v10b_parent_replay/summary.json"]
    fixed = m["v10b_fixed_receipt_plan/result.json"]
    check(not p["production"] and not fixed["production"])
    r = p["observed"]
    o = fixed["overall"]
    check(o["trials"]==sum(o["decisions"].values()) and o["decisions"]["finite_floor_only"]==len(o["prospective"]))
    return dict(services=len(r),ready=sum(v["scheduled_ok"] and v["startup"]<=6*10**9 for v in r),
                late=[v["binding"] for v in r if v["binding"]>10**9],decisions=o["decisions"])


def recalc(m):
    return dict(fits=timing(m),transfer=compare(m),release=release(m),accepted=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"133")),sort_keys=True,separators=(",",":")))
