"""Compare every registered PTB endpoint plus a transparent duplicate-exclusion diagnostic."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from long_summary import interval


def duplicate_flags(directory):
    tr=(directory/"ptb.train.txt").read_bytes()
    raw=(directory/"ptb.test.txt").read_bytes()
    blocks=[raw[i:i+33] for i in range(0,len(raw)-32,32)]
    bank=set(blocks)
    found=set()
    for j in range(len(tr)-32):
        seq=tr[j:j+33]
        if seq in bank:found.add(seq)
    return np.array([b in found for b in blocks])


def run(root,corpus):
    masks=duplicate_flags(corpus)
    names=("hepta","lif","transformer","reference","written","ngram")
    groups={a:[json.loads((root/f"{a}-{s}.json").read_text()) for s in (17,41,73)] for a in names}
    output={}
    for i,steps in enumerate((980,7840)):
        allowed=[a for a in names if i==0 or a not in ("written","ngram")]
        arms={};pairs={}
        for a in allowed:
            records=[r["epochs"][i] for r in groups[a]]
            assert all(r["updates"]==steps and r["train_tokens"]==steps*1024 for r in records)
            sequence=np.stack([np.array(r["test"]["chunk_nll"])/math.log(2) for r in records])
            assert sequence.shape==(3,len(masks))
            arms[a]={"parameters":groups[a][0].get("parameters"),"validation_bpc":[r["validation"]["bpc"] for r in records],
                     "test_bpc":[r["test"]["bpc"] for r in records],"test_acc":[r["test"]["acc"] for r in records],
                     "fit_seconds":[r["fit_seconds"] for r in records],
                     "exclude_exact_train_substring_test_bpc":sequence[:,~masks].mean(1).tolist()}
            if a!="hepta":
                ref=np.stack([np.array(r["epochs"][i]["test"]["chunk_nll"])/math.log(2) for r in groups["hepta"]])
                pairs[a]=interval((ref-sequence).mean(0))
        output[str(steps)]={"arms":arms,"paired_hepta_minus_reference":pairs}
    return {"test_duplicate_blocks":int(masks.sum()),"test_blocks":len(masks),"endpoints":output,
            "file_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*-*.json"))}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("corpus",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(run(a.root,a.corpus),sort_keys=True,indent=2,allow_nan=False)+"\n")
