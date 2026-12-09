"""Measure the untreated country-name prior from the observed content-free context."""
import json
from pathlib import Path
import sys
from score_country import choose,bootstrap

raw, scores=map(Path,sys.argv[1:])
cases=[json.loads(l) for l in (raw/"observations.jsonl").read_text().splitlines()]
baseline={r["id"]:r for r in json.loads((scores/"per_case.json").read_text())}
out={}
for order in ("canonical","reverse"):
    views=[r for r in cases if r["task"]["split"]=="test"]
    initial=[];after_num=[];after_delta=[];prior=[];ids=[]
    for case in views:
        t=case["task"];s=case["orders"][order]
        truth=baseline[t["id"]]["truth"];d=baseline[t["id"]]["decisions"][order]["raw"]
        nulls={k:v["mean"] for k,v in s["null"]["teacher_forced_scores"].items()}
        prior.append(choose(nulls)==truth)
        initial.append(d["initial"]["choice"]==truth)
        after_num.append(d["value"]["choice"]==truth)
        after_delta.append(d["difference"]["choice"]==truth)
        ids.append(t["id"])
    o={"null_correct":sum(prior),"contexts":len(views),"ids":ids}
    for name, seq in [("initial",initial),("value",after_num),("difference",after_delta)]:
        change=[int(final)-int(base) for final,base in zip(seq,prior)]
        o[name]={"correct":sum(seq),"corrected_vs_null":sum(x==1 for x in change),
                 "harmed_vs_null":sum(x==-1 for x in change),"delta_accuracy_ci":bootstrap(change)}
    out[order]=o
(scores/"null_only_reference.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
