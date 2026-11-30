"""Preserve all pre-registered endpoints and compare matched test characters."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np


def interval(arr):
    parts=[arr[i:i+32] for i in range(0,len(arr),32)]
    ids=np.random.default_rng(36910).integers(0,len(parts),size=(20000,len(parts)))
    means=np.array([v.sum() for v in parts])[ids].sum(1)/np.array([len(v) for v in parts])[ids].sum(1)
    return {"mean_hepta_minus_other":float(arr.mean()),"ci_95":np.quantile(means,[.025,.975]).tolist()}


def run(folder):
    seeds=(17,41,73)
    groups={a:[json.loads((folder/f"{a}-{s}.json").read_text()) for s in seeds] for a in ("hepta","lif","transformer","reference")}
    output={}
    for index,epoch in enumerate((2,4,8)):
        stats={};diffs={}
        for a,trials in groups.items():
            rows=[r["epochs"][index] for r in trials]
            assert all(z["epochs"]==epoch and z["tokens"]==epoch*1003520 for z in rows)
            stats[a]={"validation_bpc":[q["validation"]["bpc"] for q in rows],"test_bpc":[q["test"]["bpc"] for q in rows],
                      "test_accuracy":[q["test"]["acc"] for q in rows],"fit_seconds":[q["fit_seconds"] for q in rows]}
            if a!="hepta":
                pairs=[(np.array(h["epochs"][index]["test"]["chunk_nll"])-np.array(r["test"]["chunk_nll"]))/math.log(2)
                       for h,r in zip(groups["hepta"],rows)]
                diffs[a]=interval(np.mean(pairs,axis=0))
        output[epoch]={"arms":stats,"paired_test":diffs}
    return {"by_epoch":output,"file_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.glob("*-*.json"))}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("out",type=Path);args=p.parse_args()
    out=run(args.folder)
    args.out.write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n")
