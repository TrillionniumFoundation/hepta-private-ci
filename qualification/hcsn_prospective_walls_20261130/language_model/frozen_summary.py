"""Three matched frozen-feature comparisons at fixed token and time budgets."""
import argparse
import math
import hashlib
import json
from pathlib import Path
import numpy as np
from long_summary import interval


def run(folder):
    seeds=(17,41,73)
    groups={a:[json.loads(((folder/"frozen" if a in ("lda","ce_head") else folder)/f"{a}-{s}.json").read_text()) for s in seeds]
            for a in ("lda","ce_head","direct","hepta")}
    out={}
    for key in ("tokens","wall"):
        arms={}
        for a,rs in groups.items():
            rows=[r["budgets"][key] for r in rs]
            arms[a]={"validation_bpc":[q["validation"]["bpc"] for q in rows],"test_bpc":[q["test"]["bpc"] for q in rows],
                     "test_accuracy":[q["test"]["acc"] for q in rows],"fit_seconds":[q["fit_seconds"] for q in rows],
                     "train_tokens":[q["train_tokens"] for q in rows]}
        comparisons={}
        for a in ("lda","ce_head","direct"):
            diffs=[(np.array(h["budgets"][key]["test"]["chunk_nll"])-np.array(b["budgets"][key]["test"]["chunk_nll"]))/math.log(2)
                   for h,b in zip(groups["hepta"],groups[a])]
            comparisons[a]=interval(np.mean(diffs,axis=0))
        out[key]={"arms":arms,"hepta_minus_reference":comparisons}
    return {"by_budget":out,"file_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((folder/"frozen").glob("*-*.json"))}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("out",type=Path);args=p.parse_args()
    out=run(args.folder)
    args.out.write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n")
