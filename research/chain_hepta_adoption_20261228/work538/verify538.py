"""Reconcile local decisions across frozen upstream and experimental receipts."""
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PINS={
    "results532.json": "6e28beb0ef0389d5a9f3c46bcae0bbe8638a916a",
    "jobs532.json": "82cfc242f3a26e02e6cdc3eb77cdce2d2844ec15",
    "results533.json": "be12c207a97a94574911de89074459d4c6d10caa",
    "results534.json": "a2de66acca70eadfc58a635bdc8cd71844da5310",
    "results535.json": "90eff0b22882b75ad23e83d1205c82f173719409",
    "dispatch535.json": "1aba41145de249fbe09c3aadd5d8483dac3ac88c",
    "results536.json": "69b81f7e1a8c6cd838b605e35f11c3b6e9f13e56",
    "schedule536.json": "3d615cc3ccf0005e7f0f5992f04e407c03350106",
    "upstream536.json": "817bbf81c1c99bda2d9554bbff43e7f8c0f72baf",
    "results537.json": "838f448e36b7103cc7ef99fbf3b3bf612e061e3e"
}


def need(x):
    if not x:
        raise ValueError("receipt mismatch")


def read(n):
    k=n[-8:-5]
    b=(ROOT.parent/("work"+k)/n).read_bytes()
    need(hashlib.sha1(b"blob %d\0"%len(b)+b).hexdigest()==PINS[n])
    return json.loads(b)


def main():
    f={n:read(n) for n in PINS}
    snap=f["results532.json"]
    current=snap["660e56ddb933c9a30740599d86ea932d07dc6f5e"]
    archive=snap["5d59b9540268914794a62e8fa237caf999499314"]
    need(current["checker"]["exit_code"]==1 and archive["checker"]["exit_code"]==0)
    need((archive["evidence"]["matching"],archive["sources"]["matching"])==(43,704))
    need(not snap["production_activation"] and not snap["independent_accepted"])
    jobs=Counter(r["conclusion"] for r in f["jobs532.json"]["jobs"])
    need(jobs==dict(failure=5,success=5,skipped=4))
    graph=f["results533.json"]
    up=f["upstream536.json"]
    need(up["matched_trace_ids"]==len(graph["trace_sha256"])==32 and
         up["matching_trace_bytes_declared"]==graph["raw_bytes"] and not up["natural_quality_inferred"])
    runs=f["results534.json"]
    need(runs["before"]["remaining"]==runs["child"] and
         runs["uninterrupted"]["spent"]==runs["resumed"]["spent"])
    for k,v in runs["resumed"]["spent"].items():
        need(v==runs["before"]["spent"][k]+runs["child"][k])
    need(not runs["external_acceptance"] and not runs["retrained"])
    need(f["dispatch535.json"]["phases"][-1]["state"]=="COLLECTED")
    wire={}
    for name,z in f["results535.json"].items():
        sums=[0]*3
        threshold=[]
        for x in z["rows"]:
            need(x["selected"]==8 and x["passed_recheck"] and x["chosen"]==x["every_loss"][2])
            need(all(x["chosen"][i]<x["before"][i] and x["chosen"][i]-x["exact"][i]<=0.001 for i in (0,1)))
            a=x["selected_wire"]
            b=x["wire"][-1]
            c=x["prior_body"]
            need(a==x["wire"][2] and 0<a<c<b)
            sums=[i+j for i,j in zip(sums,(a,b,c))]
            threshold.append(Fraction(c-a,b-a))
        a,b,c=sums
        need(sums==[z[n] for n in ("selected_wire_total","exact_wire_total","prior_body_total")])
        wire[name]=dict(selected=a,full=b,prior_body=c,exact_penalty=b-c,
                        savings_vs_full=str(Fraction(b-a,b)),uniform_threshold=str(Fraction(c-a,b-a)),
                        common_ceiling_for_each_seed=str(min(threshold)))
    opt=f["results536.json"]
    plan=f["schedule536.json"]
    need(opt["first_changed"]==up["observed_replacements"]==66 and
         up["still_different"]==72-opt["first_changed"] and up["receipts"]==54)
    full=partial=0
    for m,r in zip(opt["models"],plan["models"],strict=True):
        need(r["goal"]==int("".join(map(str,m["optimal"])),2) and r["model"]==m["id"])
        for i in range(16):
            for j,key in enumerate(("transitions","next_step")):
                p=i
                seen=set()
                while p!=r["goal"]:
                    need(p not in seen)
                    seen.add(p)
                    q=(m if j==0 else r)[key][p]
                    need(p!=q and ((p^q)&~(p^m["transitions"][p]))==0)
                    p=q
                if j==0:
                    full+=len(seen)
                else:
                    partial+=len(seen)
    need([full,partial]==[plan["all_starts"][x][0] for x in ("full_totals","subset_totals")])
    t=f["results537.json"]
    need(t["max_prepare_steps"]==37 and not t["full_owner_executed"])
    return dict(git_objects=len(PINS),chain_jobs=dict(jobs),historical_files_now=current["evidence"]["matching"],
                selected_delivery=wire,actions_equal=runs["equal_actions"],
                graph_trace_ids=up["matched_trace_ids"],policy_rounds=[full,partial],
                rust_scalar_inputs=t["distinct_inputs"],end_to_end_throughput=None,
                production_decision="HOLD_NO_GO")


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
