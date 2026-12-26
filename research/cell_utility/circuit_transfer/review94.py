"""Re-add external aggregate reports. Does not claim to rerun their raw trials."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
from statistics import median
import sys

from scan_steps import check,material


def incremental(stream,isolate,times):
    results = {}
    for seed,r in stream.items():
        v = isolate[seed]
        check(len(r["arrival"])==len(v["ordered"])==8)
        for name,row in r["pooled"].items():
            c = Counter()
            for j in range(8):
                record = r["arrival"][str(8+j)][name]["unique"]
                c.update(record)
                if name in ("head","still"):
                    check(record==v["ordered"][j][2 if name=="head" else 0])
            check(dict(c)==row)
        for j,label in enumerate(("initial","converted","updated")):
            check(all(sum(a[j][k] for a in v["ordered"])==x for k,x in v[label].items()))
        check(v["initial"]==r["pooled"]["still"] and v["updated"]==r["pooled"]["head"])
        for step,j in (("offline",0),("online",1)):
            for field in ("complete","api_correct","correct","false_calls"):
                data = v[step][field]
                series = [pair[j+1][field]-pair[j][field] for pair in v["ordered"]]
                check(series==data["by_part"] and sum(series)==data["net"])
        check(v["online"]["complete"]["net"]==v["rescued"]-v["lost"])
        calls = {k:[sum(times[seed][f"{i}_{k}"][j] for i in range(8,16)) for j in (0,1)]
                 for k in ("head","new","full")}
        results[seed] = dict(complete=[v[k]["complete"] for k in ("initial","converted","updated")]+
                                   [r["pooled"][k]["complete"] for k in ("new","full")],
                             tools=v["online"]["api_correct"]["net"],elapsed=calls)
    return results


def credits(hepta,chain):
    active = {}
    for batch in (1,4,16,64):
        raw = hepta["summary"][f"active_{batch}"]
        rows = [r for r in chain["streams"] if r[0]==batch]
        check([i[1] for i in rows]==list(range(8)))
        check(3*sum(a+b for _,_,a,b in rows)==raw["queries"]==raw["proposals"])
        active[str(batch)] = [raw["success"],raw["queries"]]
    records = {}
    types = {f"{a}_{b}" for _,_,a,b in chain["streams"]}
    for panel,values in chain["panels"].items():
        z,a,b,y = (Q(t) for t in values["values"])
        check(z==0 and values["classes"].keys()==types)
        interaction = y-a-b
        check(interaction==Q(values["interaction"]))
        for names,details in values["classes"].items():
            m,n = map(int,names.split("_"))
            exit_pay = [y-b if m==1 else 0,y-a if n==1 else 0]
            grouped = [a+interaction/2,b+interaction/2]
            order = [a+interaction*n/(m+n),b+interaction*m/(m+n)]
            for key,ref in (("exit",exit_pay),("grouped",grouped),("random",order)):
                check(ref==list(map(Q,details[key])))
            check(sum(grouped)==sum(order)==y)
        records[panel] = [int(y),int(interaction)]
    return dict(actions=active,panels=records,checked=len(types)*len(records))


def columns(common,applied,times):
    check(set(times)==set(map(str,range(16)))|{"build_1","build_8"})
    times = {k:r for k,r in times.items() if k.isdigit()}
    for k,t in common["median"].items():
        trials = [v["times"][k] for v in common["trials"]]
        check(all(sum(row["calls"].values())==row["native"] for row in trials))
        check(t==median(row["native"] for row in trials))
    best = int(min(common["median"],key=common["median"].get))
    check(best==applied["winner"])
    result = {k:[sum(row[k][f] for row in times.values()) for f in ("call","worker","total")]
              for k in ("1","8")}
    wins = [sum(row["8"][f]<row["1"][f] for row in times.values()) for f in ("call","worker","total")]
    return dict(best=best,cost=result,wins=wins,
                numpy=sum(row["reference_with_solve"] for row in times.values()))


def transfer(v):
    check(not v["adopted"] and v["checks"]["restored"])
    result = {}
    for name in ("iid","stress"):
        local = v[name]["local"]["variants"]["both"]
        check(local["aligned_changed_values"]==0 and local["signed"]["action_mismatch"]==0)
        games = v[name]["closed_loop"]
        comparisons = []
        for a,r in games.items():
            if a.endswith("_archive"):
                p = games[a[:-8]+"_signed"]
                check(p["changed_plans"]==0)
                comparisons.append(a[:-8])
        result[name] = dict(mismatch=local["blind"]["action_mismatch"],aligned=len(comparisons))
    return result


def horizon(stages):
    result = {}
    for k,v in stages.items():
        totals = v["totals"]
        prefix = v["horizons"]
        check(prefix[-1]["N"]==totals["offered"]==totals["executed"])
        for name in ("ready","plan"):
            for j in ("6","8"):
                delays = [row[name+"_late"][j] for row in prefix]
                check(sorted(delays)==delays and delays[-1]==totals["late_"+name][j])
        result[k] = [row["plan_late"]["6"] for row in prefix]
    return result


def recalc(files):
    return dict(ticket=incremental(*(files[n+".json"] for n in ("stream","isolate","stream_cost"))),
                payment=credits(files["online_audit.json"],files["online_value.json"]),
                column=columns(files["hgm_block_cost.json"],files["blocked.json"],files["blocked_cost.json"]),
                e6=transfer(files["result.json"]),delay=horizon(files["summary.json"]["stages"]),
                production=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"94")),sort_keys=True,separators=(",",":")))
