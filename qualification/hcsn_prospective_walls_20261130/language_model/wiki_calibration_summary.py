"""Recheck train-only calibration, head losses, data budget and solver costs from raw receipts."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean


def summarize(root):
    rows=[]
    for seed in (17,41,73):
        path=root/f"{seed}.json"
        if not path.is_file():continue
        r=json.loads(path.read_text())
        assert r["seed"]==seed
        counts=r["verified_stage_counts"]
        assert counts==[410,410,410,409,345,64] and 1024*sum(counts)==r["total_unique_train_targets"]
        assert len(counts)==6 and r["solver"]["success"]
        assert 0<=r["a"]<=8 and 0<=r["b"]<=8
        metrics={}
        for split in ("validation","test"):
            split_metrics={}
            for name in ("original_409","lda_345","prior_only","calibrated"):
                d=r[split][name]
                assert len(d["chunk_nll"])==1024 and d["n"]==65536
                assert abs(mean(d["chunk_nll"])/math.log(2)-d["bpc"])<1e-12
                split_metrics[name]=d["bpc"]
            metrics[split]=split_metrics
        rows.append({"seed":seed,"a":r["a"],"b":r["b"],"observed_byte_classes":r["observed_byte_classes"],
                     "solver_evaluations":r["solver"]["calls"],"gradient":r["solver"]["gradient"],
                     "last_stage_times":r["last_stage_times"],"scores":metrics,
                     "receipt_sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    return {"rows":rows,"mean_held_scores":{s:{k:mean(x["scores"][s][k] for x in rows)
             for k in ("original_409","lda_345","prior_only","calibrated")}for s in ("validation","test")}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args()
    args.out.write_text(json.dumps(summarize(args.root),indent=2,sort_keys=True,allow_nan=False)+"\n")
