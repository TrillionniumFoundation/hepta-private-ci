"""Compute paired fit/validation/system clocks, with all passing and failing held endpoints."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median


def run(root):
    sums={};ratios={}
    for dataset in ("shakespeare","ptb"):
        sums[dataset]={};ratios[dataset]={}
        cache={}
        methods=("written","BP","BP72") if dataset=="ptb" else ("written","BP")
        for m in methods:
            rs=[json.loads((root/f"{dataset}-{s}-{r}-{m}.json").read_text()) for s in (17,41,73) for r in range(2)]
            sums[dataset][m]={"runs":len(rs),"validation_pass":sum(q["reached"] for q in rs),
                "test_as_good":sum(q["test_as_good_as_direct"] for q in rs),"steps_by_seed":[rs[i]["updates"] for i in (0,2,4)],
                "test_bpc_by_seed":[rs[i]["test"]["bpc"] for i in (0,2,4)],
                "validation_bpc_by_seed":[rs[i]["validation"]["bpc"] for i in (0,2,4)]}
            for k in ("fit_seconds","validation_monitor_seconds","in_process_to_validation_seconds","cold_to_validation_seconds"):
                sums[dataset][m][k+"_median"]=median(q[k] for q in rs)
            cache[m]=rs
        for m in methods[1:]:
            pairs=list(zip(cache[m],cache["written"]));row={}
            for k in ("fit_seconds","cold_to_validation_seconds"):
                vals=[a[k]/b[k] for a,b in pairs]
                row[k+"_bp_over_written_median"]=median(vals);row[k+"_bp_faster_count"]=sum(v<1 for v in vals)
            ratios[dataset][m]=row
    return {"summaries":sums,"paired_ratios":ratios,"raw_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*.json")) if p.name!="summary.json"}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    a.output.write_text(json.dumps(run(a.directory),sort_keys=True,indent=2,allow_nan=False)+"\n")
