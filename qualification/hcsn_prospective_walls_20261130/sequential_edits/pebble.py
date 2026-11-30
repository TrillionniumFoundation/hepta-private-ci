"""Subject-disjoint external confirmation for the fixed incremental estimators."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import torch

from compressed import experiment
from libras import HERE, trial


EXPECT={"TRAIN":("386510e5e22d7d62e7b6885fbe64b54e18d088be",146),
        "TEST":("359a7787d9e8e1e671c5e4fa164fc6871ad36d45",158)}


def load(root,part):
    raw=(root/f"GesturePebbleZ2_{part}.ts").read_bytes()
    source,n=EXPECT[part]
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==source
    lines=raw.decode("utf-8").splitlines()
    first=next(i+1 for i,v in enumerate(lines) if v.strip().lower()=="@data")
    xs=[];labels=[];hashes=[]
    for line in lines[first:]:
        if not line.strip():continue
        seq,label=line.strip().rsplit(":",1)
        values=seq.split(",")
        while values and values[-1].strip().lower() in ("?","nan",""):values.pop()
        x=np.array([float(v) for v in values])
        assert np.isfinite(x).all() and len(x)>=6
        hashes.append(hashlib.sha256(b"hcsn-pebble-v1\0"+x.astype("<f8").tobytes()).hexdigest())
        x=x/max(1.,np.abs(x).max())
        xx=[]
        for t in range(6):
            b=x[t*len(x)//6:(t+1)*len(x)//6]
            xx.append([b.mean(),np.mean(b**2)**.5])
        xs.append(xx);labels.append(int(label)-1)
    assert len(xs)==n and sorted(set(labels))==list(range(6))
    return (torch.tensor(xs,dtype=torch.float64),torch.nn.functional.one_hot(torch.tensor(labels),6).double(),
            np.array(hashes)),{"rows":n,"classes":np.bincount(labels).tolist(),"sha256":hashlib.sha256(raw).hexdigest(),
                               "unique":len(set(hashes))}


def main():
    pa=argparse.ArgumentParser();pa.add_argument("data",type=Path);pa.add_argument("result",type=Path);args=pa.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    train,tr=load(args.data,"TRAIN");held,te=load(args.data,"TEST")
    cross=len(set(train[2]) & set(held[2]))
    f=torch.tensor(json.loads(subprocess.check_output(["node","-e","console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))",
                                                       str(HERE.parent/"bit_channel"/"study.cjs")])),dtype=torch.float64)
    primary=[];comp=[]
    for seed in (17,41,73):
        for moving in (False,True):
            primary.append(trial(seed,moving,train,held[:2],f,group_size=2))
            comp.append(experiment(seed,moving,train,held[:2],f,group_size=2))
    final=[r["stages"][-1]["heads"] for r in primary if r["schedule"]=="moving"]
    checks={
        "fixed_identity_all_phases":all(s["heads"]["arrival_counts"]["true_excess_risk"]<1e-20 for r in primary if r["schedule"]=="fixed" for s in r["stages"]),
        "moving_stale_positive_all_final":all(h["arrival_counts"]["true_excess_risk"]>1e-10 for h in final),
        "anchors_reduce_current_risk_final_n_of_three":sum(h["two_anchors"]["true_excess_risk"]<h["arrival_counts"]["true_excess_risk"] for h in final),
        "arrival_old_accuracy_beats_replace_final_n_of_three":sum(h["arrival_counts"]["old"]["accuracy"]>h["replace"]["old"]["accuracy"] for h in final),
        "compressed_max_word_logit_error":max(s["compressed_score_error"] for r in comp for s in r["stages"])}
    result={"train":tr,"test":te,"cross_split_identical_input_groups":cross,"checks":checks,"primary":primary,"compressed":comp}
    args.result.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
