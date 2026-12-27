"""Reconcile pinned numerical tables. No private data, network access or deployments."""
from datetime import datetime
from pathlib import Path
import json

import arrival_cutoff as risk
import arrival_wait as wait
import matched_recheck as matched
import price_sign_exact as price
import shared_recheck as shared
import terminal_pairs as terminal

ROOT = Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("inconsistent summary")


def read(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def scan():
    latest = read("snap217")
    identities = set()
    reports = []
    for old,new in zip(read("snap207")["observations"],latest["observations"],strict=True):
        check(not new["added"] and not new["deleted"] and old["size"]==new["size"])
        check(old["repo"]==new["repo"] and new["time"]>old["time"])
        changes = new["changes"]
        check(len(changes)==len({v["branch"] for v in changes}))
        prev = old["main"]
        for x in changes:
            check(x["ancestor"]==x["from"] and not x["behind"] and x["status"]=="ahead")
            if x["branch"]=="main":
                check(prev==x["from"])
                prev = x["to"]
            check(x["paths"]<300 or x["expanded"] and len(x["roots"])==2)
            for file,digest in x["docs"]:
                check(file.endswith(".md") and len(digest)==40)
                identities.add(digest)
        check(prev==new["main"])
        reports.append(dict(branches=new["size"],moved=len(changes),docs=sum(len(x["docs"]) for x in changes),
                       paths=sum(x["paths"] for x in changes),commits=sum(x["ahead"] for x in changes)))
    a = latest["followup"]
    check(a["from"]==a["ancestor"]==latest["observations"][0]["main"]==terminal.REV)
    check(a["to"]==shared.REV and a["status"]=="ahead" and a["behind"]==0)
    prev = read("commits_protected")[-1]
    extra = read("commits_sparse")
    for h,p,t in extra:
        check(p==prev[0] and t>=prev[2] and len(h)==40)
        prev = [h,p,t]
    duration = datetime.fromisoformat(prev[2].replace("Z","+00:00"))-datetime.fromisoformat("2026-12-26T05:35:44+00:00")
    return dict(repos=reports,distinct_docs=len(identities),followup=[a["ahead"],a["paths"],len(a["docs"])],
                prior_to_report=prev[0],additional=len(extra),span_seconds=int(duration.total_seconds()))


def scoring():
    tab = read("sparse_score")
    check(tab["prior"]==tab["actions"]==read("language_route")["digest"])
    check(len(tab["states"])==8 and tab["saves"])
    for k,r in tab["states"].items():
        check(r["old_diff"]==r["new_diff"]==0)
        s = r["values"]["8"]
        check(sum(s["fanout"])==tab["test"] and sum(i*v for i,v in enumerate(s["fanout"]))==s["edges"])
        check(sum(s["loads"]["4"])==s["edges"] and s["edges"]*155==s["net"])
        check(s["wire_verified"] and s["levels_ok"])
    actual = read("score_cells")
    replies = count = 0
    for wave in actual["waves"].values():
        model = tab["states"][str(wave["state"])]
        for b,r in wave["by_level"].items():
            expect = model["values"][b]
            check([entry["n"] for entry in r["responses"]]==expect["loads"]["4"])
            check(r["with_install"]==expect["with_index"]+model["endpoint_all"])
            replies += sum(x["n"] for x in r["responses"])
            count += r["cases"]
    plans = read("cell_layout")["states"]
    for k,plan in plans.items():
        for name in ("learned","original","frequency"):
            check(plan["summary"][name]==sum(f["methods"][name]["edges"] for f in plan["folds"]))
        check(plan["summary"]["original"]==tab["states"][k]["values"]["8"]["edges"])
    p = plans["7"]
    check(p["quality_gate"] and not p["pays_one_transfer"] and not plans["3"]["peak_pass"])
    return dict(comparisons=8*(tab["anchors"]+tab["test"]),edges=p["summary"],replies=replies,
                replayed=count,local=tab["states"]["7"]["values"]["8"]["local"])


def activate():
    parsed = read("arrival_wait")
    for dim,v in parsed.items():
        for field,b in (("nonempty",False),("including_start",True)):
            check(wait.decide(v["counts"],b)==v[field])
        for k,r in enumerate(v["counts"]):
            check(read("sparse_score")["states"][str(k)]["lang"][-int(dim):]==r)
    limit = risk.solve(read("arrival_hist"))
    check(limit==read("arrival_cutoff"))
    held = parsed["6"]["held"]
    return dict(declines=[v["wait"]["declines"] for v in held],limit=limit["maximum_excluded"],
                effect=limit["expected_gain_upper"])


def summary():
    p = price.suite()
    check(p==read("price_sign_result"))
    t = terminal.audit(read("terminal_projection"))
    check(t==read("terminal_pairs"))
    return dict(branches=scan(),scores=scoring(),activation=activate(),terminal=t["passes"],
                price_leaves=[p[k][-1]["negative"] for k in ("base","fast")],
                shared=shared.verify(read("shared_projection")),matched=matched.verify(read("matched_projection")),
                independent_owners=False,settlement=False,production=False)


if __name__=="__main__":
    print(json.dumps(summary(),sort_keys=True,separators=(",",":")))
