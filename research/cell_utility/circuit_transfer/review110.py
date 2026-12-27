"""Cross-branch checkpoint with source-identity, latency and transfer counters."""
import json
from math import comb
from pathlib import Path
import sys

from scan_steps import check, material
from review_transfer import wsp


def routes(f):
    binding = f["robust_edge.json"]
    out = {}
    for limits in binding["results"]:
        domain = limits["domain"]
        raw = f["learned_"+domain+".json"]
        for plan,reports in raw["totals"].items():
            row = reports["all"]
            check(len(reports["teachers"])==4)
            for key in row:
                check(sum(t[key] for t in reports["teachers"])==row[key])
            check(row["net100"]==100*row["matches"]-row["requests"])
            if plan in raw["graphs"]:
                check(sum(map(sum,raw["graphs"][plan]))==row["requests"])
        t = {k:v["all"] for k,v in raw["totals"].items()}
        links = raw["links"]
        check(len(links)==len(binding["edges"])==12)
        check([(x["node"],x["to"]) for x in links]==list(map(tuple,binding["edges"])))
        margin = sum(x["gained"]-x["lost"] for x in links)
        check(margin==t["safe"]["matches"]-t["local"]["matches"])
        check(sum(x["requests"] for x in links)==t["safe"]["requests"])
        check(limits["local"]==t["local"]["net100"] and limits["pooled"]==t["pooled"]["net100"])
        check(limits["required"]==limits["pooled"]-limits["local"])
        for j,s in enumerate(limits["filters"]):
            check(j==s["budget"] and s["tested"]==sum(comb(12,i) for i in range(j+1)))
        out[domain] = [len(raw["seeds"]),raw["distinct_graphs"],margin,t["safe"]["requests"],
                       t["safe"]["net100"]-limits["local"],limits["required"],limits["best_case"]]
    return out


def ticket(f):
    comparisons = []
    for seed in ("41","83","127"):
        q = f["selection_score.json"][seed]["scores"]
        e = f["entry_score.json"][seed]["scores"]
        g = f["grid_score.json"][seed]
        for plan in (q,e,g):
            for r in plan.values():
                u,v = r["feedback"],r["observed"]
                for target in (u,v):
                    for k,value in target["all"].items():
                        check(value==target["legacy"][k]+target["novel"][k])
                    check(target["all"]["rows"]==4700)
                check(u["all"]["complete"]==v["all"]["complete"])
        def row(v):
            z = v["feedback"]
            return [z["all"]["complete"],z["novel"]["complete"],sum(z["correct"]),z["all"]["false_calls"]]
        main = g["main"]
        check(main["passed"]==all(main["checks"].values()))
        comparisons.append([row(v) for v in (q["main"],e["main"],main,e["bp8"])]+[main["passed"]])
    return comparisons


def native(f):
    x = f["trajectory-useful-learning/hsc.json"]
    replay = f["ticket/hsc.json"]
    carry = f["hsc_carry.json"]
    check(replay["artifact"]==x["meta"]["build"]["artifact_sha256"])
    check(sorted(carry["matched"])==sorted(x["cases"]) and not x["production"] and not carry["payment"])
    cases = list(replay["cases"].values())
    check(all(c["bytes"]==8+2*c["nonzero"]+4*c["rows"] for c in cases))
    first = f["fb533828-native-qualification-r1.summary-v2.json"]
    bad = [r for r in first["stages"] if r["status"]!="PASS"]
    check(first["matrix_terminal"]["exit_code"]==1)
    check([r["tests"]["passed"] for r in bad if r["exit_code"]==0]==[0])
    tcp = f["retained-tcp-republication-comparison.json"]
    check(tcp["archive_identical"] and tcp["archive_before"]["sha256"]==tcp["archive_after"]["sha256"])
    check(not tcp["production_activation"])
    for m in tcp["members"]:
        check(m["identical"] and m["before_sha256"]==m["after_sha256"])
    x64 = f["combined-node-independent-readback.json"]
    check(not x64["whole_node_qualified"] and not x64["production_activation"])
    check(sum(r["member_count"] for r in x64["archives"])==x64["total_archive_members"])
    return dict(hsc=[len(carry["matched"]),len(cases),sum(c["rows"] for c in cases),sum(c["nonzero"] for c in cases)],
                stages=len(first["stages"]),fails=[r["name"] for r in bad],members=len(tcp["members"]),
                sources=x64["source_count"],archive_members=x64["total_archive_members"])


def service(f):
    changes = f["v10b_quota_handoff/summary.json"]
    late = {}
    for q in (25,100):
        runs = [r for r in changes["samples"] if r["quota"]==q]
        check(len(runs)==6 and all(r["new_distinct"]%160==0 for r in runs))
        total = sum(r["new_distinct"]//160 for r in runs)
        counts = []
        for j in (0,1):
            check(all(r["per_budget"][j]["budget_ns"]==(6+2*j)*10**9 for r in runs))
            counts.append(sum(r["per_budget"][j]["observed_late"] for r in runs))
        late[str(q)] = [total]+counts
    warm = f["v10b_warm_entry/summary.json"]
    passed = {}
    for g in warm["groups"]:
        n,k = g["batch"],g["k"]
        subset = [r for r in warm["rows"] if r["batch"]==n and r["k"]==k]
        check(len(subset)==2 and sorted(r["backlog_ns"] for r in subset)==sorted(g["backlog_ns"]))
        for j,w in enumerate(g["windows"]):
            for row in subset:
                s = row["windows"][j]
                check(s["margin_ns"]==w["budget"]-row["backlog_ns"])
                check(s["on_time"]==(s["margin_ns"]>=0))
            check(sum(row["windows"][j]["on_time"] for row in subset)==w["original"])
            check(sum(row["windows"][j]["with_fixture"] for row in subset)==w["including_file"])
            if j==0 and w["original"]==2:
                passed[str(n)] = min(k,passed.get(str(n),k))
    for r in f["v10b_history_scope/summary.json"].values():
        check(r["positive"]==r["rows"]*160 and r["recovered"]==r["last"]*160)
        check(r["native"]["admit"]["verify_history_calls"]==2*r["rows"])
        check(r["native"]["activate"]["verify_history_calls"]==r["rows"])
    size = []
    for w in f["v10b_dependency_walk/summary.json"].values():
        h = w["height"]
        check(w["all_rechecked"]==h*160 and w["new_distinct_confirmed"]==160*w["onward"])
        check(sum(w["calls_per_walk"])==5*h+3==w["loop_queries"])
        size.append([h,w["loop_queries"]])
    return dict(late=late,retained=passed,queries=sorted(size))


def recalc(f):
    participation = {}
    for k,row in f["group_credit_check.json"].items():
        check(row["gepa"]==row["unique"]+row["repeated"])
        participation[k] = [row["models"],row["repeated"],row["unique"]+row["unobserved"]]
    suite = f["settle_version_suite.json"]
    check(len(suite["passed"])==len(set(suite["passed"]))==24)
    return dict(transfer=wsp(f),routes=routes(f),ticket=ticket(f),native=native(f),service=service(f),
                participation=participation,external=len(suite["external"]),qualified=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"110")),sort_keys=True,separators=(",",":")))
