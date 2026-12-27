"""Recompute summaries from published numeric objects without re-executing upstream models."""
from fractions import Fraction as F
import json
from math import isclose,sqrt
from pathlib import Path
import sys
from scan_steps import HERE,check,material


def scores(d):
    r = d["free"]
    check(sum(r["by_class"])==r["correct"]==3971-r["false_call"]+r["hits"])
    return r["complete"]


def actions(m):
    x = lambda s:m["action_transfer/"+s+".json"]
    old = json.loads((HERE/"review130.json").read_bytes())["action"]
    summary = {}
    for seed,q in old.items():
        label = "joint8_"+seed
        base = x("majorize")[label]
        fast = x("accelerate")[seed]
        weights = x("conditional")["scores"]["main"+seed]
        start = q["joint8"][0]
        check(scores(base["prior"])==scores(base["stages"]["0"]["score"])==start)
        last = scores(base["stages"]["64"]["score"])
        short = scores(fast["full"]["scores"]["16"]["metrics"])
        check(short==scores(fast["packed"]["scores"]["16"]["metrics"]))
        check(short<last<q["plain8"][0])
        times = [x("majorize_ns")[label]["updates"]["64"],x("accelerate_ns")[seed]["full"]["16"][0]]
        check(times[0]>times[1]>0)
        summary[seed] = [start,scores(weights),last,short,q["plain8"][0],*times]
    return summary


def routing(m):
    x = m["cell_routing_20261226/paired_receipts.json"]
    y = m["cell_routing_20261226/route_actions.json"]
    results = {}
    for h,tag in enumerate(("baseline","context")):
        v = x[tag]["routes"]
        for name,r in v.items():
            check([sum(col) for col in zip(*r["families"],strict=True)]==r["total"])
            a,b,c,d = r["total"][:4]
            check(100*b-c-5*d==a)
        for model,route in (("q_plain_bp","semantic"),("raw_23","lexical")):
            part = y[model][h*512:(h+1)*512]
            check(len(part)==512 and all(0<=e<16 for e in part))
            check(sum(e.bit_count() for e in part)==v[route]["total"][5])
        results[tag] = [v[k]["total"] for k in ("lexical","semantic","priced")]
    loss = [b-a for a,b in zip(results["baseline"][2],results["context"][2],strict=True)]
    p = x["pairs"]
    check(loss==p["delta"] and p["twice_branch"]==[2*t for t in loss] and not any(p["twice_route"]))
    check(not x["clear"])
    return results


def payload(m):
    earlier = m["direct_compose_exit/results.json"]["domains"]
    results = {}
    for domain,strategies in m["direct_compose_needed/results.json"]["domains"].items():
        by_rule = {}
        for name,tables in strategies.items():
            for order,r in tables.items():
                baseline = r["baseline"]
                frozen = earlier[domain]["rules"][name]["deployed"][order]
                check(all(frozen[k]==v for k,v in baseline.items()))
                for row in r["cost"].values():
                    check(row["bytes"]+row["saved"]==baseline["exact_bytes"])
                    check(all(row[k]==baseline[k] for k in ("dispatch","replies","writes")))
                    check(row["state_queries"]<=baseline["query"])
            fixed = tables["fixed"]
            by_rule[name] = [fixed["baseline"]["exact_bytes"],fixed["cost"]["attached"]["bytes"]]
        results[domain] = by_rule
    price = m["defer/results.json"]["utility"]["all"]
    before,after = price["L.J"],price["W.J"]
    check(before["ok"]==after["ok"]==before["wrong"]==after["wrong"]==6)
    results["wait"] = [sum(before[k]-after[k] for k in ("orders","products")),
                       after["cents"]-before["cents"],after["cents"]]
    return results


def edits(m):
    train,hold,extra,release = [m["fp_robust/"+k+".json"] for k in ("benchmark","holdout","construct","release")]
    check(len({p["e6"] for p in (train,hold,extra,release)})==1)
    check(hold["seed"]==release["seed"]!=train["seed"] and hold["worlds"]==release["n"]==512)
    fit = train["panels"]["1.0"]
    cross = hold["panels"]["1.0"]
    check(fit["fit"]["chosen"]==len(fit["fit"]["changed_rows"])==2)
    record = cross["transfer"]["primary_direct"]
    check(not record["approved"])
    benefit = []
    for law in ("learned","independent"):
        a = fit["score"]["laws"][law]
        b = cross["score"]["laws"][law]
        check(b["primary_direct_gate"]["metrics"]==b["base"]["metrics"])
        check(a["direct"]["delta"]["J"]>0 and b["primary_direct"]["delta"]["J"]<0)
        for part,method in ((a,"direct"),(b,"primary_direct"),(b,"robust")):
            diff = part[method]["metrics"]["J"]-part["base"]["metrics"]["J"]
            check(isclose(diff,part[method]["delta"]["J"],abs_tol=1e-12))
        benefit.append([round(v,9) for v in (a["direct"]["delta"]["J"],b["primary_direct"]["delta"]["J"],
                                               b["robust"]["delta"]["J"])])
    tasks = []
    for task in extra["tasks"]:
        direct = task["outcomes"]["simplex"]
        check(direct["plans"]==task["outcomes"]["SLSQP"]["plans"])
        check(direct["proved"] and len(direct["delta"])==49)
        check(isclose(sqrt(sum(v*v for v in direct["delta"])),direct["norm"],abs_tol=1e-7))
        tasks.append([task["n"],task["level"],task["certificate"]["changes"],direct["norm"]])
    check(tasks[0][:3]==[192,1,3])
    check(not isclose(tasks[0][3],fit["fit"]["direct"]["receipt"]["l2"]))
    items = release["items"]
    check(not items["transfer"]["accepted"] and items["transfer"]["reason"]=="chronology")
    check(items["direct"]["plans"]==items["gradient"]["plans"])
    for tag in ("direct","gradient"):
        w = items[tag]
        check(w["accepted"] and w["readback"]["restored"] and w["readback"]["words"]==49)
        check(isclose(float(F(*w["lower_exact"])),w["lower"],abs_tol=1e-12))
        for group in w["certificates"].values():
            check(sorted(map(int,group))==w["rows"] and all(r["proved"] and r["minimum"]>0 for r in group.values()))
    return dict(primary=record,changes=benefit,further=tasks,rebuild=[len(items["direct"]["rows"]),items["direct"]["lower"]])


def acceptance(m):
    data = m["v10b_utility_controls/observations.json"]
    rows,summary = data["cases"],data["summary"]
    unique = {r["output_key"] for r in rows if r["adoption"]}
    check(len(unique)==summary["unique_useful_outputs_actually_adopted"])
    check(sum(int(r["adoption"]) for r in rows)==summary["downstream_adoption_events"])
    check(not any(summary[k] for k in ("independent_accepted","ordinary_hepta_entry","public_reward_authority")))
    check(sum(sum(r["operations"].values()) for r in rows)==summary["cost_totals"]["operations"])
    for r in rows:
        check(F(*r["gain"])==F(*r["levels"][str(r["mask"])])-F(*r["levels"]["0"]))
    controls = m["v10b_utility_controls/controls.json"]["variants"]
    check(sorted(r["mask"] for r in controls)==list(range(8)))
    same = []
    for v in controls:
        check(not v["preliminary"]["eligible"])
        if v["same_active_map"]:
            same.append(v["mask"])
            check(all(q["primary"]==[0,0,[0,1],0] for q in v["panels"].values()))
    q = m["v10b_campaign_accounting/results.json"]
    check(not q["production"] and q["network_capacity"] is None)
    a = q["all"]
    check(a["planned"]==a["absent"]+a["observed"] and a["observed"]==a["confirmed"]+a["unknown"])
    return dict(adoption=[len(rows),sum(int(r["adoption"]) for r in rows),len(unique)],same=same,
                campaign=[a[k] for k in ("planned","absent","confirmed","unknown")])


def recalc(m):
    return {f.__name__:f(m) for f in (actions,routing,payload,edits,acceptance)}


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"139")),sort_keys=True,separators=(",",":")))
