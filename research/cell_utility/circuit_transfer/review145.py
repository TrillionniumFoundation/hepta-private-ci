"""Independent arithmetic and consistency checks on published aggregates, no model reruns."""
from collections import Counter
from fractions import Fraction as F
from math import isclose,comb
from pathlib import Path
import json
import sys

from scan_steps import check,material


def edit(m):
    q = m["qwen_full/first.json"]
    s = m["qwen_full/smoke.json"]
    check(q["config"]["meta"]==s["loaded"] and not q["activation"])
    h = s["cases"]
    check([v["k"] for v in h]==["base","both","lower","upper","base"])
    check(h[0]["hash"]==h[-1]["hash"] and len({v["hash"] for v in h})==4)
    out = {}
    for name,row in q["next"].items():
        parts = [row[k] for k in ("copy","lookup","arithmetic","units")]
        total = row["all"]
        for label in ("correct","top1"):
            check(sum(v[label] for v in parts)==total[label])
            if name!="base":
                c = q["paired"][label][name]
                check(sum(c.values())==40 and c["both"]+c["gain"]==total[label])
                check(c["both"]+c["loss"]==q["next"]["base"]["all"][label])
        check(isclose(sum(v["nll"] for v in parts)/4,total["nll"],abs_tol=1e-10))
        out[name] = [*(v["correct"] for v in parts),total["correct"],total["top1"],round(total["nll"],6)]
    return out


def head(m):
    x,y,z = (m["action_transfer/"+k+".json"] for k in ("binary","envelope","stack"))
    check(x["test"]==y["test"]==z["test"])
    def score(v):
        row = v["free"]
        check(row["complete"]==v["given"]["complete"])
        check(sum(row["by_class"])==row["correct"]==3971-row["false_call"]+row["hits"])
        return [row[k] for k in ("complete","hits","false_call","correct")]
    intervals = [x["lower"],x["upper"],y]
    bounds = [score(r["both"]) for r in intervals]
    check(len({r[0] for r in bounds})==len({r["individual"] for r in intervals})==1)
    check(z["checks"]["reverse"]["match"] and z["checks"]["stale_error"]>0)
    return dict(bounds=bounds,individual=y["individual"],bytes=sum(z["first"]),
                scores={k:score(v) for k,v in z["scores"].items()})


def stream(m):
    r,t = m["stream30/results.json"]["trial"],m["timing/results.json"]
    a = r["aggregate"]
    check(len(r["cases"])==a["runners"]==a["overlapping"])
    check(a["tool_started"]==a["tool_completed"] and r["ending_rows"]==r["active"]==0)
    c = Counter(v["status"] for v in r["cases"].values())
    check(c["learned"]==r["learned"]==1 and c["denied"]==3)
    q = r["partitions"]
    check(q["supplied"]==q["unique_items"]+q["retry_items"])
    stats = Counter()
    times = []
    count = 0
    for panel in t["panel"].values():
        for key,p in panel.items():
            count += t["repeats"]
            v = p["follow"]
            check(sum(v[k] for k in ("correct","wrong","missing"))==v["total"]==2*t["repeats"])
            if key[1]=="N":
                check(v["missing"]==v["total"])
                continue
            stats.update({k:v[k] for k in ("correct","wrong","missing","ahead_ms")})
            if key[0]=="P":
                times.append([v["lead_ns"][1],p["versus_N"]["wall"][1]])
    check(count==t["measured"]==t["runners"]-5 and t["withdrawn"]==2)
    return dict(cases=dict(c),events=q,measured=count,later=dict(stats),
                normal_ns=[[min(v),max(v)] for v in zip(*times,strict=True)])


def teachers(m):
    a = m["cell_routing_20261226/ballot_analysis.json"]
    b = m["cell_routing_20261226/ballot_replay.json"]
    check(a["plans"]==b["plans"] and a["upstream"]==b["upstream"])
    for k,src in a["sources"].items():
        v = b["records"][k]
        check(src["n"]==len(set(src["accepted"])) and v["prefix"]==src["prefix"][:3])
        for arm,w in src["arms"].items():
            check(w["held"]==list(map(sum,zip(*w["groups"],strict=True))))
            check(v[arm]==[w["probe"][:3],w["held"][:3]])
    check(a["sources"]["q"]==a["sources"]["first"] and not a["passes"])
    t = m["student_teacher_crosslongest/results.json"]
    results = {}
    for name,domain in t["domains"].items():
        profile = domain["profiles"]["1/three"]
        p = profile["policies"]["local"]
        check(p["wins"]+p["losses"]+p["ties"]==domain["accounts"])
        check(abs(sum(profile["lengths"].values())-1)<1e-8)
        results[name] = [profile["configurations"],p["saving"],p["wins"],p["losses"]]
    return dict(verified=b["records"],mixed=results)


def relay(m):
    a = m["direct_compose_history/results.json"]["domains"]
    b = m["direct_compose_lazy/results.json"]["domains"]
    out = {}
    for k,d in a.items():
        x = b[k]
        check(sum(x["endpoints"])==x["requests"])
        sizes = []
        for law in ("eager","lazy","lru32"):
            mode = x["modes"][law]
            if law=="lazy":
                check(x["distinct_per_index"]==[r["misses"] for r in mode["1"]])
            sizes.append(sum(r["retained_bytes"] for r in mode["1"]))
        counts = []
        for policy in d["policies"].values():
            for method in policy.values():
                v = method["cost"]
                check(v["attempts"]==v["confirmed"]==x["requests"])
                check(v["all_bytes"]==sum(v[r] for r in
                      ("payload","headers","receipt","ack","commit","previous_control","reset","reset_echo")))
            counts.append([policy[n]["cost"]["all_bytes"] for n in ("zlib","mixed")])
        out[k] = [x["requests"],sizes,counts]
    return out


def chain(m):
    x = m["v10b_routed_training/panels.json"]
    y = m["v10b_routed_training/ceiling.json"]
    z = m["v10b_expert_coverage/coverage.json"]
    check(not any(x[k] for k in ("ordinary_hepta_entry","production_activation","public_reward_eligible")))
    check(not any(z[k] for k in ("independent","ordinary_hepta","production","public_reward")))
    check(y["posthoc"] and not y["score_granted"])
    a, = [v for v in x["trials"][0]["arms"] if v["artifact"]==y["model"]]
    consumer = a["panels"]["consumer"]
    old = F(*consumer["accuracy"])
    singles = [F(*r) for r in consumer["single"]]
    strongest = max(F(*v) for t in x["trials"][0]["arms"] for v in t["panels"]["consumer"]["single"])
    check(old-max(singles)>0 and old-strongest==F(*consumer["vs_best_pool"])<0)
    rows = {}
    for t in z["trials"]:
        for k,v in t["panels"].items():
            p = v["primary"]
            check(not p[-1] and not p[-2])
            for role in ("anchor","controls"):
                w = v[role]
                if w=="anchor":
                    check(v["anchor"]["actual"]==p)
                    continue
                files = w["files"]
                check(len(files)==v["files"] and sum(r[0] for r in files)==v["rows"]==sum(v["active"]))
                for n,h,c,b,fix,up,down in files:
                    # A calibrated external control can be right when none of the three experts are.
                    unavoidable = h+fix-c
                    check(0<=unavoidable<=down<=h and up<=fix<=n-h and b-h==up-down and 0<=b<=c<=n)
                    if role=="anchor":
                        check(unavoidable==0)
                check([sum(col) for col in list(zip(*files,strict=True))[4:]]==
                      [w[k] for k in ("correctable_rows","corrections","regressions")])
                for name,j in (("actual",3),("ceiling",2)):
                    wins,loss,delta,_,_ = w[name]
                    check([sum(r[j]>r[1] for r in files),sum(r[j]<r[1] for r in files)]==[wins,loss])
                    check(sum(F(r[j]-r[1],r[0]) for r in files)/len(files)==F(*delta))
                check(sum(F(r[3],r[0]) for r in files)/len(files)==F(*v["accuracy"]))
                if role=="controls":
                    check(p==w["actual"])
            if t["name"]=="model":
                prev = y["panels"][k]
                check(v["prior_accuracy"]==a["panels"][k]["accuracy"])
                check(prev["observed_wins"]==v["prior"]["actual"][0])
                check(prev["recoverable_files"]==v["prior"]["ceiling"][0])
                check(prev["max_gain"]==v["prior"]["ceiling"][2])
            rows[t["name"]+"/"+k] = [v["anchor"]["ceiling"][0],*p[:2],p[-1]]
    return dict(six=rows,consumer=[round(float(100*v),4) for v in [old,*singles,strongest]])


def live(m):
    x = m["v10b_reader_overlap/summary.json"]
    check(not x["production"])
    result = {}
    for mode in ("serial","copy"):
        rows = [v for v in x["trials"] if v["mode"]==mode]
        check(all(r["worst"]<=6000000000 and r["combined"]==(r["binding"]<=1000000000) for r in rows))
        overlaps = [v for r in rows for v in r["signed_overlaps"]]
        check(len(rows)==4 and len(overlaps)==20 and all((v>0)==(mode=="copy") for v in overlaps))
        result[mode] = [len(rows),sum(r["combined"] for r in rows),min(overlaps),max(overlaps)]
    def state(row):
        return row[0],row[1],tuple(row[2])
    for k,v in m["cell_v10b_sustainable_supply/report.json"]["periodic"].items():
        graph = {state(head):set(map(state,tails)) for head,tails in v["period_relation"]}
        reach = frozenset([state(v["initial"])])
        seen = set()
        for n in v["reachable_counts"]:
            check(n==len(reach))
            seen.add(reach)
            reach = frozenset(z for y in reach for z in graph[y])
        check(reach in seen and bool(reach)==v["sustainable"])
        result[k] = v["reachable_counts"]
    p = m["cell-routing-20261226/paired_paths.json"]
    for r in p["balanced"]:
        check(sum(n for _,n in r["early"])==r["false"])
        check(r["false"]+r["pruned"]==r["orders"]==comb(2*r["half"],r["half"]))
    result["early"] = [[r["half"],r["false"],r["orders"]] for r in p["balanced"]]
    return result


def recalc(m):
    return {f.__name__:f(m) for f in (edit,head,stream,teachers,relay,chain,live)}


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"145")),sort_keys=True,separators=(",",":")))
