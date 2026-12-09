"""Audit the normal owner, same-cost control and independent process recovery."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import sys

import numpy as np

root=Path(__file__).resolve().parent
out=Path(sys.argv[1])
load=lambda p:json.loads(p.read_text())
tasks={t["case_id"]:t for t in load(root/"tasks.json")}
import csv
with (root/"public-country-source.csv").open() as f:
    pop={r["country"]:int(r["population"]) for r in csv.DictReader(f)}
ids=lambda t:"country:"+hashlib.sha256(t.encode()).hexdigest()[:24]
train={c for t in tasks.values() if t["split"]=="train" for c in (t["exact"],t["coarse"])}
test={c for t in tasks.values() if t["split"]=="test" for c in (t["exact"],t["coarse"])}
excluded={c for t in load(root/"excluded-country-tasks.json") for c in t["display_order"]}
assert len(train)==len(test)==48 and len(excluded)==72
assert not(train&test or train&excluded or test&excluded)
panels={};by_case={}
for policy in ("never","always","unresolved","six_geometry","six_hash","six_learned"):
    ordinary=load(out/f"ordinary-{policy}.json")
    live=load(out/f"live-{policy}.json");cold=load(out/f"cold-{policy}.json")
    assert ordinary["choices"]==live["choices"]==cold["choices"]
    assert ordinary["calls"]==live["calls"]==cold["calls"]
    assert live["pid"]!=cold["pid"]
    assert live["receipt_digest"]==cold["receipt_digest"]
    assert live["receipts"]==cold["receipts"]
    assert live["retained_after"]==cold["retained_before"]==cold["retained_after"]
    assert all(r["status"]=="committed" and r["state_applied"] and not r["requires_recovery"] for r in live["receipts"])
    n=sum(live["calls"].values());assert n==len(live["receipts"])
    counts=Counter();cases={}
    for key,c in live["choices"].items():
        t=tasks[key];a,b=t["exact"],t["coarse"];expected=a if (pop[a]>pop[b])==(t["direction"]=="higher") else b
        correct=c["record"]["country"]==expected
        assert ids(c["record"]["country"])==c["object_id"] and c["record"]["population"]==pop[c["record"]["country"]]
        before=c["initial_fallback"]==ids(expected)
        counts.update(correct=int(correct),extra=int(c["used_exact"]),corrected=int(correct and not before),
                      harmed=int(not correct and before),wrong_stop=int(not before and not c["used_exact"]),
                      unnecessary=int(before and c["used_exact"]))
        cases[key]={"correct":correct,"initial_correct":before,"extra":c["used_exact"],"truth":expected,"selected":c["record"]["country"]}
    assert n==72+2*counts["extra"]
    panels[policy]={**counts,"original_owner_receipts":n,"retrievals":48+counts["extra"],
                    "numeric_decisions":24+counts["extra"],"original_reported_work_units":sum(r["work_units"] for r in live["receipts"]),
                    "ordinary_ns":ordinary["elapsed_ns"],"live_owner_ns":live["elapsed_ns"],"cold_replay_ns":cold["elapsed_ns"],
                    "committed_replay_receipts":len(cold["receipts"]),"receipt_digest":live["receipt_digest"],"live_pid":live["pid"],"cold_pid":cold["pid"]}
    by_case[policy]=cases
assert [panels[p]["correct"] for p in ("never","always","unresolved")]==[18,24,24]
assert [panels[p]["extra"] for p in ("never","always","unresolved")]==[0,24,12]
assert all(panels[p]["extra"]==6 for p in ("six_geometry","six_hash","six_learned"))
keys=sorted(by_case["never"]);samples=np.random.default_rng(82659).integers(0,24,size=(5000,24))
contrasts={}
for p in ("six_geometry","six_hash","never"):
    d=np.array([int(by_case["six_learned"][k]["correct"])-int(by_case[p][k]["correct"]) for k in keys])
    contrasts["six_learned minus "+p]={"wins":int((d>0).sum()),"losses":int((d<0).sum()),"accuracy_delta":float(d.mean()),
                                           "fixed_policy_paired_ci95":np.percentile(d[samples].mean(axis=1),[2.5,97.5]).tolist()}
summary={"policies":panels,"contrasts":contrasts,"train_countries":len(train),"heldout_countries":len(test),"previously_excluded":len(excluded),
         "training_router":load(out/"router.json"),"original_cell_steps":sum(p["original_owner_receipts"] for p in panels.values()),
         "replay_steps":sum(p["committed_replay_receipts"] for p in panels.values()),"receipts_and_frontiers_match_all":True}
(out/"summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
(out/"per_case.json").write_text(json.dumps(by_case,sort_keys=True,indent=2)+"\n")
print({p:(v["correct"],v["extra"]) for p,v in panels.items()})
