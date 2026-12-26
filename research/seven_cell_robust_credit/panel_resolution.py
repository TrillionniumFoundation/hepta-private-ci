"""Diagnose the frozen quantizer, independent of policy, without changing the panel scores."""
import json
from pathlib import Path
import sys

import numpy as np

from panel_run import HERE,PHASES,check,digest,matrix,pin,tasks


def profile(x):
    warm = np.abs(np.diff(x[:168],axis=0))
    median = np.sort(warm,axis=0)[83]
    s = np.maximum(1,median)
    ticks = np.arange(168,len(x)-15,17)
    reward = tasks(x)
    rows = []
    for j,offset in enumerate((0,2,4,12,14)):
        t = ticks+offset
        old,new = x[t-1],x[t]
        truth = x[t+1]
        a,b = np.abs(truth-old),np.abs(truth-new)
        def loss(delta):
            q = np.minimum(128,(32*delta+s)//(2*s))
            return np.minimum(1024,q*q//4)
        fixed,moved = loss(a),loss(b)
        check(np.array_equal(fixed-moved-64,reward[:,:,j]),"same values")
        clipped = (fixed==1024)&(moved==1024)
        disagree = a!=b
        rows.append(dict(n=int(a.size),raw_different=int(disagree.sum()),
            raw_better=int((a>b).sum()),raw_worse=int((a<b).sum()),
            clipped_both=int(clipped.sum()),lost_to_clip=int((clipped&disagree).sum()),
            lost_to_round=int(((~clipped)&disagree&(fixed==moved)).sum()),
            same_loss=int((fixed==moved).sum()),after_price_positive=int((fixed-moved>64).sum()),
            missing_positive_cols=int(((fixed-moved>64).sum(axis=0)==0).sum())))
    total = {k:sum(row[k] for row in rows) for k in rows[0] if k!="missing_positive_cols"}
    check(total["same_loss"]==total["n"]-total["raw_different"]+total["lost_to_clip"]+total["lost_to_round"],
          "exhaustive tie partition")
    return dict(columns=int(x.shape[1]),flat=int((warm.max(axis=0)==0).sum()),
                zeros=int((median==0).sum()),nonzero_steps=int((warm>0).sum()),
                total=total,stages=dict(zip("ABCDE",rows,strict=True)),tasks=pin(reward.tobytes()))


def run(repo):
    groups = {}
    for phase,labels in PHASES.items():
        prior = json.loads((HERE/f"panel_{phase}.json").read_bytes())["groups"]
        for key in labels:
            entry = profile(matrix(repo,key)[0])
            check(entry["tasks"]==prior[key]["tasks"],"panel tasks")
            groups[key] = entry
    return dict(groups=groups,code={k:digest(HERE/k) for k in
                  ("panel_resolution.py","panel_run.py","panel_B.json","panel_C.json")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
