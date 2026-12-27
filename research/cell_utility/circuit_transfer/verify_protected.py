"""Reconcile pinned tables, finite native vectors and release metadata with the standard library."""
from datetime import datetime
import json
from pathlib import Path
import statistics
import damage_cost
import test_price_step

ROOT = Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("inconsistent release record")


def get(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def branch_summary():
    rows = []
    blobs = set()
    for repo,prior in zip(get("snap207")["observations"],get("review198")["scan"],strict=True):
        check(not repo["added"] and not repo["deleted"] and repo["size"]==prior["heads"])
        changes = repo["changes"]
        check(len(changes)==len(set(a["branch"] for a in changes)))
        old = prior["main"]
        for a in changes:
            check(a["status"]=="ahead" and a["ancestor"]==a["from"] and a["behind"]==0)
            check(a["paths"]<300 or a["expanded"]>0 and len(a["roots"])==2)
            if a["branch"]=="main":
                check(a["from"]==old)
                old = a["to"]
            for name,h in a["docs"]:
                check(name.lower().endswith(".md") and len(h)==40)
                blobs.add(h)
        check(repo["main"]==old)
        rows.append(dict(moved=len(changes),paths=sum(a["paths"] for a in changes),
                         docs=sum(len(a["docs"]) for a in changes),heads=repo["size"],
                         trees=sum(a["expanded"] for a in changes),commits=sum(a["ahead"] for a in changes)))
    check(len(blobs)==248)
    chain = get("commits_heads")[0][-1][0]
    following = get("commits_protected")
    for h,par,t in following:
        check(par==chain and len(h)==40)
        chain = h
    return dict(repos=rows,unique_docs=len(blobs),additional=len(following),prior_to_report=chain,
                seconds_since_first=int((datetime.fromisoformat(t)-
                datetime.fromisoformat("2026-12-26T05:35:44Z")).total_seconds()))


def score_summary():
    prior = get("protected")["scores"]
    extra = get("protected_fourth")
    check(extra["all"]["primary"] and not extra["all"]["secondary"])
    check(extra["no_prior_match"]["primary"] and extra["no_prior_match"]["secondary"])
    prior["f"] = extra["all"]["rows"]
    total = {}
    for k in ("parent","linear","unprotected","B16","L16","solve","bp"):
        total[k] = [sum(r[k][s] for r in prior.values()) for s in ("fresh","seen")]
    for row in prior.values():
        check(row["solve"]["lang"]==row["bp"]["lang"])
        check(all(a>b for a,b in zip(row["solve"]["lang"][4:],row["parent"]["lang"][4:])))
    check(total["solve"]==[2570,1913] and total["parent"]==[2397,1815])
    table = get("language_route")
    check(table["summary"]["full"]["correct"]==total["solve"][0])
    for k,r in table["summary"].items():
        check(r["net"]==r["correct"]-total["solve"][0]==sum(r["gains"]))
        check(sum(r["wtl"])==864 and not r["replace"])
    check(get("damage_cost")==damage_cost.result())
    return dict(correct=total,common=[p["fraction"] for p in table["joint"]])


def online():
    a = get("protected_stream")
    step = get("cached_gradient")
    check(a["checks"]["counts"]==dict(paths=36,boundaries=216,events=9360,edits=8208))
    check(max(a["checks"]["max_error"].values())<1e-8)
    check(get("stream_control")["control"]["edits"]==step["verification"]["changes"]==228)
    check(len(step["ns"])==30)
    direct = sum(x<y for x,y in step["ns"])
    ratio = statistics.median(y/x for x,y in step["ns"])
    check(step["summary"]["direct_wins"]==direct and abs(step["summary"]["reverse_over_direct"]-ratio)<1e-12)
    check(not step["summary"]["direct_advantage"] and not step["summary"]["reverse_advantage"])
    return dict(direct_wins=direct,reverse_over_direct=ratio)


def result():
    run = get("price_run")
    test_price_step.validate(run)
    check(get("wsp_check")["passing"]==0)
    return dict(scan=branch_summary(),actions=score_summary(),times=online(),
                native_cases=[run[k]["candidate"]["completed_cases"] for k in ("direct","step")],
                production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(result(),sort_keys=True,separators=(",",":")))
