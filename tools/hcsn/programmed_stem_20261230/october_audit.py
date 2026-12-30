"""Verify collection accounting and recompute eligibility from the public projection.

This checks internal consistency. Re-fetches cannot recover mutable source history.
"""
import json
from pathlib import Path
from collections import Counter

from check_october import read_data
from trace804 import digest, require

HERE = Path(__file__).resolve().parent


def verify(panel, receipt):
    require(receipt["data"] == digest(panel.read_bytes()), "panel mismatch")
    rows = read_data(panel)
    counts = {"support":Counter(), "target":Counter()}
    arming, event_ids = [], set()
    for row in rows:
        for key in ("support","target"):
            if key not in row:
                require(row["status"] in ("ineligible","unknown_history"),"missing target window")
                continue
            w = row[key]
            if "error" in w:
                counts[key]["errors"] += 1
                continue
            agg = counts[key]
            require(0 <= w["seen"] == min(w["total"],80), "snapshot prefix")
            require(w["pages"] == max(1,(w["seen"]+w["per_page"]-1)//w["per_page"]),"page count")
            require(w["seen"] == sum(w["excluded"].values())+w["unique_candidates"],
                    "reason partition")
            for k in ("seen","pages","unique_candidates"):
                agg[k] += w[k]
            agg["truncated_sources"] += int(w["total"]>80)
            agg["queried"] += 1
            for reason, count in w["excluded"].items():
                agg[reason] += count
            if key == "support":
                n = w["largest"]
                require(n <= w["unique_candidates"] and
                        ((0<=n<8 and row["status"]=="ineligible") or n==len(row["history"])>=8),
                        "support filter")
                agg["retained"] += len(row["history"])
            else:
                removed = 0
                for reason in ("other_workflow","seen_support","excess"):
                    agg[reason] += w[reason]
                    removed += w[reason]
                require(w["unique_candidates"] == len(row["targets"])+removed,"target filter")
                agg["retained"] += len(row["targets"])
        history = list(row["history"])
        for r in row["targets"]:
            n = sum(e["updated_at"] < r["created_at"] for e in history)
            require(n>=8, "cold start")
            arming.append(n)
            history.append(r)
        for e in history:
            require(e["id"] not in event_ids, "repeated event id")
            event_ids.add(e["id"])
    require(len(arming)==receipt["coverage"]["targets"],"target count")
    return dict(data=receipt["data"], counts=counts, distinct_retained_run_ids=len(event_ids),
                available_context_range=[min(arming),max(arming)] if arming else None)


if __name__=="__main__":
    result = verify(HERE/"OCTOBER_PANEL.json",json.loads((HERE/"OCTOBER_RESULTS.json").read_bytes()))
    print(json.dumps(result,indent=2,sort_keys=True))
