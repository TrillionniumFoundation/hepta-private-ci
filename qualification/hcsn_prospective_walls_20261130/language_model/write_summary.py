"""Summarize direct sender programs and validate deployment from the saved checkpoint."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from long_summary import interval


def run(root):
    seeds=(17,41,73)
    folder=root/"layer_write"
    sets={a:[json.loads((folder/f"{a}-{s}.json").read_text()) for s in seeds] for a in ("written","permuted_input","random_second")}
    for a in ("hepta","lda","direct","ngram"):
        loc=root/"frozen" if a=="lda" else root
        sets[a]=[json.loads((loc/f"{a}-{s}.json").read_text())["budgets"]["tokens"] for s in seeds]
    arms={}
    pairs={}
    for a,records in sets.items():
        arms[a]={"validation_bpc":[r["validation"]["bpc"] for r in records],"test_bpc":[r["test"]["bpc"] for r in records],
                 "test_acc":[r["test"]["acc"] for r in records],"fit_seconds":[r["fit_seconds"] for r in records]}
        if a!="written":
            arr=[(np.array(h["test"]["chunk_nll"])-np.array(r["test"]["chunk_nll"]))/math.log(2) for h,r in zip(sets["written"],records)]
            q=interval(np.mean(arr,axis=0))
            pairs[a]={"mean_written_minus_reference":q["mean_hepta_minus_other"],"ci_95":q["ci_95"]}
    return {"arms":arms,"pairs":pairs,"file_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.glob("*-*.json"))}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(run(a.root),sort_keys=True,indent=2)+"\n")
