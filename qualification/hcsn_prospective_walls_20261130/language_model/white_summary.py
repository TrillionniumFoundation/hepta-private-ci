"""Compare value/gradient-equivalent initialization against all registered controls."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from long_summary import interval


def load(path):return json.loads(path.read_text())


def row(root,dataset,arm,seed,stage):
    if arm=="white":return load(root/"white"/f"{dataset}-{seed}.json")["epochs"][stage]
    if dataset=="ptb":return load(root/"ptb"/f"{arm}-{seed}.json")["epochs"][stage]
    if stage==1:return load(root/"long"/f"{arm}-{seed}.json")["epochs"][-1]
    if arm=="reference":return load(root/"white"/f"shakespeare-reference-{seed}.json")
    return load(root/f"{arm}-{seed}.json")["budgets"]["tokens"]


def summarize(root):
    result={}
    for ds in ("shakespeare","ptb"):
        result[ds]={}
        for i in (0,1):
            rows={a:[row(root,ds,a,s,i) for s in (17,41,73)] for a in ("white","hepta","reference","transformer")}
            comp={};scores={}
            for a,rs in rows.items():
                scores[a]={"validation_bpc":[r["validation"]["bpc"] for r in rs],"test_bpc":[r["test"]["bpc"] for r in rs]}
                if a!="white":
                    array=[(np.array(x["test"]["chunk_nll"])-np.array(y["test"]["chunk_nll"]))/math.log(2)
                           for x,y in zip(rows["white"],rs)]
                    ci=interval(np.mean(array,axis=0))
                    comp[a]={"white_minus_reference":ci["mean_hepta_minus_other"],"ci95":ci["ci_95"]}
            result[ds][i]={"arms":scores,"paired":comp}
    return {"data":result,"raw_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/"white").glob("*-*.json"))}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(summarize(a.root),sort_keys=True,indent=2,allow_nan=False)+"\n")
