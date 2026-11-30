"""Summaries and paired non-overlapping 1024-character block bootstrap on held text."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean,median
import numpy as np


def summarize(root):
    arms=("hepta","lif","transformer","direct","ngram")
    seeds=(17,41,73)
    reports={a:[json.loads((root/f"{a}-{s}.json").read_text()) for s in seeds] for a in arms}
    sums={}
    diffs={}
    for key in ("tokens","wall"):
        sums[key]={}
        for a in arms:
            rows=[r["budgets"][key] for r in reports[a]]
            sums[key][a]={metric:[z[metric] for z in rows] for metric in ("updates","train_tokens","fit_seconds")}
            for part in ("validation","test"):
                for metric in ("bpc","ppl","acc"):
                    vals=[z[part][metric] for z in rows]
                    sums[key][a][part+"_"+metric]=vals
            if a in ("hepta","lif","transformer"):
                sums[key][a]["block_displacement"]=[z["sender_or_block_displacement"] for z in rows]
            if a=="ngram":
                sums[key][a]["written_counts"]=[z["distinct_counts"] for z in rows]
        diffs[key]={}
        for a in arms[1:]:
            arr=np.mean([(np.array(x["budgets"][key]["test"]["chunk_nll"])-np.array(y["budgets"][key]["test"]["chunk_nll"]))/math.log(2)
                         for x,y in zip(reports["hepta"],reports[a])],axis=0)
            # Chunks in a bootstrap block are adjacent in the original held source.
            blocks=[arr[i:i+32] for i in range(0,len(arr),32)]
            idx=np.random.default_rng(95288).integers(0,len(blocks),(20000,len(blocks)))
            sample=np.array([b.sum() for b in blocks])[idx].sum(1)/np.array([len(b) for b in blocks])[idx].sum(1)
            diffs[key][a]={"hepta_minus_reference_test_bpc":arr.mean(),"paired_block_ci95":np.quantile(sample,[.025,.975]).tolist(),
                           "num_clusters":len(blocks)}
    params=[reports[a][0]["parameters"] for a in arms[:3]]
    return {"summary":sums,"paired_test_differences":diffs,
            "trainable_parameters":dict(zip(arms[:3],params)),
            "source":reports["hepta"][0]["source"],
            "result_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*-*.json"))}}


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("folder",type=Path);ap.add_argument("out",type=Path)
    a=ap.parse_args();r=summarize(a.folder)
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n")
    for k,arms in r["summary"].items():
        for a,z in arms.items():
            print(k,a,*[round(mean(z[m]),4) for m in ("validation_bpc","test_bpc","test_acc","fit_seconds","train_tokens")])
        print(r["paired_test_differences"][k])
