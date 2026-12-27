"""Independent aggregate checks for receipts pinned in source124.json."""
from fractions import Fraction as F
from itertools import permutations
from pathlib import Path
from statistics import median
import json
import sys

from scan_steps import material,check


def graft(m):
    out = {}
    for tag in ("0_L0","0_L1","0_L2","1_L2"):
        seed,lo,storage,center = (m[k+tag+".json"] for k in ("seed","cancel","storage","center"))
        for name in ("host","donor","level","seed"):
            check(len({q[name] for q in (seed,lo,storage,center)})==1)
        a = seed["arms"]
        static,bp = a["static"],a["bp_shared"]
        for q in (static,bp):
            check(q["changed"]==1021 and q["qa"]==q["qb"]==10000 and q["rollback"])
        check(static["audit"]["qa_logits_changed"]==static["fp32"]["prediction_disagreements"]==0)
        check(storage["records"]["static"]["delta"]==static["delta"])
        low = lo["tests"]["low_norm"]
        check(storage["records"]["low_norm"]["delta"]==low["delta"])
        check(low["qa"]==low["qb"]==10000)
        formats = {}
        for bits in ("fp16","bf16"):
            one,two = (storage["records"][k][bits] for k in ("static","low_norm"))
            adj = center["metrics"][bits]
            same,new = adj["same_bytes"],adj["centered"]
            check(all(z["qa"]==10000 for z in (one,two,same,new)))
            check(new["qb"]==10000 and new["changed"]==same["changed"]==1021)
            formats[bits] = [z["qb"] for z in (one,two,same,new)]
        out[tag] = dict(formats=formats,params=seed["params"],design=seed["design_cpu_s"],
                        bp=bp["train_cpu_s"],norm=[static["norm"],low["norm"]],plain=a["bp_native"]["qb"])
    return out


def timing(m):
    measured,leave = m["owner_early.json"],m["owner_leave.json"]
    check(not measured["production"] and not leave["independent"])
    out = {}
    for task,x in measured["rows"].items():
        times = {k:median(r[k] for r in x["full"][1:]) for k in ("direct","early","oracle")}
        check(x["medians"]==times and len(x["full"])==7)
        gone = leave["rows"][task]
        for k,y in gone.items():
            check(not y["records"] and len(y["steps"])==8)
            check(y["address0"]==leave["rows"][task[:-1]+"0"][k]["address0"])
        u = m["owner_increment.json"][task]
        check(u["one"]==8 and u["two"]==28 and u["empty"])
        out[task] = [x["steps"],times["direct"],times["early"],times["oracle"],
                     round(times["early"]/times["direct"],3),round(times["oracle"]/times["direct"],3)]
    return out


def joint(m):
    worlds,report = m["ridge_worlds.json"],m["ridge_credit.json"]
    before,after = m["ridge_sdk_script.json"],m["ridge_sdk_resolved.json"]
    fix = m["ridge_refine_script.json"]
    check(worlds["comparison"]["before"]==before["plan"]==m["ridge_script.json"]["plan"])
    check(worlds["comparison"]["after"]==after["plan"]==fix["plan"])
    check(not report["authority"] and not report["payment"] and worlds["players"]==report["players"])
    x = {}
    raw = {}
    for k,n,d,*panels in worlds["rows"]:
        x[k] = [F(v[7],v[6]) for v in panels]
        raw[k] = [v[1] for v in panels]
    check(set(x)==set(range(64)))
    total = {i:sum(x[i])/3 for i in x}
    base = report["results"]["balanced"]
    check(total[63]==F(*base["full"]) and max(total.values())==F(*base["best"]))
    check(raw[63]==[after["results"]["script"][k][1] for k in worlds["panels"]])
    check(sum(z["queries"] for z in fix["results"].values())==5276)
    check(sum(z["changes"] for z in fix["results"].values())==1)
    changes = []
    for i in range(6):
        pairs = [(k,k|(1<<i)) for k in x if not k&(1<<i)]
        lost = [(u,v) for u,v in pairs if any(a>b for a,b in zip(x[u],x[v]))]
        changes.append([len(lost),sum(total[b]>total[a] for a,b in lost)])
        check(sum(total[b]<total[a] for a,b in pairs)==base["changes"][i]["negative"])
    credit = [F(0)]*6
    for order in permutations(range(6)):
        old = 0
        for i in order:
            new = old|(1<<i)
            credit[i] += total[new]-total[old]
            old = new
    check([q/720 for q in credit]==[F(*v) for v in base["shapley"]])
    return dict(full=raw[63],small=raw[23],harm=list(map(sum,zip(*changes))),shapley=[str(x/720) for x in credit],
                full_macro=str(total[63]),full_micro=str(F(sum(raw[63]),2638)))


def pilot(m):
    src = m["v10b_dependency_profile/smoke.json"]
    a,b = src["control"],src["optimized"]
    for row in (a,b):
        check(row["clocks"]["inclusion_due"]["within_six"]==row["confirmations"]==10240)
    own = lambda v:sum(v["phases_ns"][k] for k in ("admission","activation"))
    drop = [1-own(b)/own(a),1-b["process_cpu_ns"]/a["process_cpu_ns"]]
    check([v>=z for v,z in zip(drop,(.05,.03))]==[src["gate"]["owner_5pct"],src["gate"]["cpu_3pct"]])
    for k in ("capacity_service","burst_envelope","retained_stream"):
        x = m["v10b_"+k+"/summary.json"]
        check(not x["production"] and x["qualification"]=="HOLD_NO_GO")
    return drop


def contrast(m):
    out = []
    for label in ("retention","coverage"):
        c = m["contrast_gate_review.json"][label]
        main = c["main"]
        check([x-y for x,y in zip(main["total"],c["controls"]["E"]["total"])]==main["delta"])
        check(sum(main["periods"])==main["delta"][0] and not main["passed"])
        depth = m["contrast_depth.json"][label]["depths"]
        check(depth[0]["constrained_max_wins"]==c["capacity"]["constrained_max_wins"])
        out.append([*main["delta"],*(row["constrained_max_wins"] for row in depth)])
    return out


def control(m):
    r = m["wb_control/results.json"]
    check(r["seed_range"]==[0,63])
    return {k:[v[m]["achieves"] for m in ("static","bp_last","bp_all")] for k,v in r["horizon"].items()}


def recalc(m):
    return dict(graft=graft(m),timing=timing(m),joint=joint(m),pilot=pilot(m),
                contrast=contrast(m),control=control(m),qualified=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"124")),sort_keys=True,separators=(",",":")))
