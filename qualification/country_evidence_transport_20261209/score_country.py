"""Score all preregistered policies on the original observed likelihoods."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
STAGES = ("initial", "value", "difference")


def tiebreak(name):
    return hashlib.sha256(("hepta-country-rank:"+name).encode()).hexdigest()


def choose(scores):
    return min(scores, key=lambda c:(-scores[c],tiebreak(c)))


def bootstrap(values):
    values = np.asarray(values,dtype=float)
    resamples = np.random.default_rng(82409).integers(0,len(values),size=(5000,len(values)))
    return np.percentile(values[resamples].mean(axis=1),[2.5,97.5]).tolist()


def score(source, output):
    output.mkdir(exist_ok=True)
    cases=[json.loads(s) for s in (source/"observations.jsonl").read_text().splitlines()]
    labels=json.loads((ROOT/"score_only.json").read_text())
    known_tasks=json.loads((ROOT/"tasks.json").read_text())
    assert [r["task"] for r in cases]==known_tasks
    assert len({v for t in known_tasks for v in t["display_order"]})==72
    original=json.loads((source/"costs.json").read_text())
    assert original["hooks"]=={"model":288,"head":288} and original["sequences"]==576 and original["sql_reads"]==108
    individual=[]
    for case in cases:
        t=case["task"]; key=t["id"];truth=labels[key]["winner"];candidates=t["display_order"]
        assert truth in candidates
        other=next(c for c in candidates if c!=truth)
        strong=case["deterministic"]
        assert strong["value"]==strong["difference"]==truth
        item={"id":key,"split":t["split"],"truth":truth,"stratum":labels[key]["stratum"],
              "deterministic":strong,"decisions":{},"costs":{}}
        for order, stages in case["orders"].items():
            item["decisions"][order]={}
            item["costs"][order]={}
            for stage, d in stages.items():
                assert hashlib.sha256(d["prompt"].encode()).hexdigest()==d["context_sha256"]
                item["costs"][order][stage]={k:d[k] for k in ("sequences","true_tokens","padded_tokens","wall_ns")}
                for name,p in d["teacher_forced_scores"].items():
                    assert len(p["ids"])==len(p["logp"]) and np.isclose(np.mean(p["logp"]),p["mean"])
            for method in ("raw","calibrated"):
                records={}
                for stage in STAGES:
                    scores={c:stages[stage]["teacher_forced_scores"][c]["mean"] for c in candidates}
                    if method=="calibrated":
                        for c in candidates:scores[c]-=stages["null"]["teacher_forced_scores"][c]["mean"]
                    records[stage]={"choice":choose(scores),"scores":scores,"truth_margin":scores[truth]-scores[other]}
                item["decisions"][order][method]=records
        individual.append(item)
    assert sum(r["deterministic"]["unresolved"] for r in individual if r["split"]=="test")==12

    summary={}
    for split in ("development","test"):
        panel=[r for r in individual if r["split"]==split];n=len(panel)
        result={"n":n,"models":{},"deterministic":{},"order_sensitivity":{}}
        for method in ("raw","calibrated","deterministic"):
            for paid in ("value","difference"):
                for policy in ("never","always","unresolved"):
                    correct_before=[];correct_after=[];delta=[];margin_shifts=[]
                    cost={"extra_reads":0,"total_reads":n,"first_then_final_forwards":0,
                          "minimum_forwards":0,"sequences_minimum":0,"tokens_minimum":0,
                          "measured_forward_s_minimum":0.}
                    totals={"stopped_wrong":0,"correctable_wrong_stop":0,"look_on_correct":0,"harmful_look":0,
                            "helpful_look":0,"ambiguous_correct":0,"certain_correct":0}
                    for r in panel:
                        ref=r["deterministic"];amb=ref["unresolved"]
                        go=(policy=="always" or (policy=="unresolved" and amb))
                        act=paid if go else "initial";truth=r["truth"]
                        if method=="deterministic":
                            before=ref["initial"]==truth;after=ref[act]==truth;both=ref[paid]==truth
                        else:
                            d=r["decisions"]["canonical"][method]
                            before=d["initial"]["choice"]==truth;after=d[act]["choice"]==truth;both=d[paid]["choice"]==truth
                            margin_shifts.append(d[paid]["truth_margin"]-d["initial"]["truth_margin"])
                            # Structural policies know whether to look from SQL alone.
                            # The initial prompt supplies all context in either branch.
                            run_states=(["null"] if method=="calibrated" else [])+[act]
                            cost["first_then_final_forwards"]+=len(run_states)+int(go)
                            cost["minimum_forwards"]+=len(run_states)
                            for stage in run_states:
                                cs=r["costs"]["canonical"][stage]
                                cost["sequences_minimum"]+=cs["sequences"]
                                cost["tokens_minimum"]+=cs["true_tokens"]
                                cost["measured_forward_s_minimum"]+=cs["wall_ns"]/1e9
                        cost["extra_reads"]+=int(go);cost["total_reads"]+=int(go)
                        totals["stopped_wrong"]+=int(not go and not before)
                        totals["correctable_wrong_stop"]+=int(not go and not before and both)
                        totals["look_on_correct"]+=int(go and before)
                        totals["harmful_look"]+=int(go and before and not after)
                        totals["helpful_look"]+=int(go and not before and after)
                        totals["ambiguous_correct" if amb else "certain_correct"]+=int(after)
                        correct_before.append(int(before));correct_after.append(int(after));delta.append(int(after)-int(before))
                    stats={**totals,**cost,"correct":sum(correct_after),"correct_initial":sum(correct_before),
                           "net_corrections":sum(delta),"paired_delta_ci95":bootstrap(delta),
                           "fixed_utility":(sum(correct_after)-0.10*cost["extra_reads"])/n}
                    if margin_shifts:
                        stats["paid_minus_initial_true_margin_mean"]=float(np.mean(margin_shifts))
                        stats["paid_minus_initial_true_margin_median"]=float(np.median(margin_shifts))
                        stats["paid_improved_truth_margin"]=sum(v>0 for v in margin_shifts)
                    result["deterministic" if method=="deterministic" else "models"][f"{method}/{paid}/{policy}"]=stats
        for method in ["raw","calibrated"]:
            for state in STAGES:
                different=0;reversed_correct=0;ensemble_correct=0
                for r in panel:
                    x=r["decisions"]["canonical"][method][state];y=r["decisions"]["reverse"][method][state]
                    different+=int(x["choice"]!=y["choice"]);reversed_correct+=int(y["choice"]==r["truth"])
                    combined={c:(w+y["scores"][c])/2 for c,w in x["scores"].items()}
                    ensemble_correct+=int(choose(combined)==r["truth"])
                result["order_sensitivity"][method+"/"+state]={"unordered_pair_changes":different,
                    "reversed_order_correct":reversed_correct,"two_order_mean_correct":ensemble_correct,
                    "two_order_context_count_per_item":2*(1+int(method=="calibrated"))}
        summary[split]=result
    for tool in ("value","difference"):
        r=summary["test"]["deterministic"]
        assert r[f"deterministic/{tool}/never"]["correct"]==18
        assert r[f"deterministic/{tool}/unresolved"]["correct"]==24
        assert r[f"deterministic/{tool}/unresolved"]["extra_reads"]==12
    for filename, obj in [("summary.json",summary),("per_case.json",individual)]:
        (output/filename).write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"test":{k:v["correct"] for k,v in summary["test"]["models"].items() if k.endswith("always") or k.startswith("raw/value")}},indent=2))

if __name__=="__main__":
    score(Path(sys.argv[1]),Path(sys.argv[2]))
