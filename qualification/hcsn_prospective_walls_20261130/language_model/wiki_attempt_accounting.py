"""Keep retry and device costs distinct from the fit-clock rows used for model comparisons."""
import argparse
import json
from pathlib import Path
from collections import Counter


def summarize(root):
    old=json.loads((root/"resource_recovery.json").read_text())
    old_floor=sum(r["known_previous_fit_seconds_not_reusable_floor"] for r in old["failed_attempts"])
    assert abs(old_floor-old["aggregate_unreused_prior_fit_seconds_lower_bound"])<1e-8
    retries=root/"superseding-attempts.jsonl"
    events=[json.loads(x) for x in retries.read_text().splitlines()] if retries.exists() else []
    counts=Counter(str(e["returncode"]) for e in events if e["event"]=="return")
    failed=[e for e in events if e.get("returncode",0)!=0]
    completed={}
    for arm in ("physical","reference","lif","transformer","hybrid"):
        for seed in (17,41,73):
            p=root/f"{arm}-{seed}.json"
            if not p.is_file():continue
            r=json.loads(p.read_text())
            ck=r["marks"]["8M"]
            assert ck["train_bytes"]==8388608 and ck["updates"]==8192
            completed[p.stem]={"device":r["device"],"affinity":r["cpu_affinity"],
                 "torch":r["torch"],"fit_seconds":ck["fit_seconds"],"successful_worker_complete_seconds":r["complete_seconds"],
                 "warm_start_and_reconstruction_checks":r.get("recovery_events",[]),
                 "original_or_new_2M_seconds":r["marks"]["2M"]["fit_seconds"],
                 "original_or_new_wall_updates":r["marks"]["wall"].get("updates")}
    return {"canonical_neural_receipts":len(completed),"completed":completed,
        "legacy_non_reusable_fit_seconds_floor":old_floor,"legacy_failed_attempts":len(old["failed_attempts"]),
        "later_logged_controller_returncodes":dict(counts),
        "later_failed_attempt_elapsed_with_slot_queue_seconds":sum(x["elapsed_including_slot_queue"] for x in failed),
        "later_attempts_registered_including_current":sum(x['event']=='launch' for x in events),
        "failed_seconds_meaning":"Controller duration includes queue, imports and fitted updates retained in Adam checkpoints. These durations must not be interpreted as entirely lost model-training seconds or added to the older lost-fit floor.",
        "partial_observability":"Earlier ad-hoc recovery driver processes without explicit start-time receipts are excluded from later charged durations."}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.write_text(json.dumps(summarize(a.root),indent=2,sort_keys=True)+"\n")
