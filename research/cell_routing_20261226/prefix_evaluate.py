"""Evaluate every predeclared expert set. Writes no text, weights, or IDs."""
import json
from pathlib import Path
import sys

import numpy as np

from chapter_replication import check,save,digest,SEEDS,HERE
from chapter_score import vector_id,PANELS
from prefix_experiment import PLAN,TRAIN,SCORE,PANEL,MASS,TEST,EXPERTS
from prefix_kernel import online,account,validate,SHARE,GROUPS

KEYS = (*PANELS,*TEST)
REFS = ("default","gru","full_equal","pair8_equal")
METHODS = ("equal","posterior","share")
ALL = (*EXPERTS,*(k+"_"+m for k in GROUPS for m in METHODS))
PROPOSAL = "full_posterior"


def compare(joint):
    n = len(joint)
    diff = joint[:,[ALL.index(k) for k in REFS]]-joint[:,[ALL.index(PROPOSAL)]]
    result = {}
    for k,v in zip(REFS,diff.T,strict=True):
        leave = (v.sum()-v)/(n-1)
        result[k] = dict(n=n,wins=int((v>0).sum()),ties=int((v==0).sum()),
                         losses=int((v<0).sum()),mean=v.mean(),total=v.sum(),
                         deleted=[leave.min(),leave.max()],id_deltas=vector_id(v))
    return result


def run(folder,out):
    identity = folder/"streams.json"
    data = json.loads(identity.read_bytes())
    check((data["train"],data["scores"],data["panel"],data["archive"],data["plan"])==
          (TRAIN,SCORE,PANEL,MASS,PLAN) and data["experts"]==list(EXPERTS) and
          data["script"]==digest(HERE/"prefix_experiment.py"),"streams")
    check([(r["seed"],r["key"]) for r in data["rows"]]==
          [(s,k) for s in SEEDS for k in KEYS],"coverage")
    joint = np.zeros((data["paired"]["retained"],len(ALL)))
    out.mkdir()
    rows = []
    timings = []
    for r in data["rows"]:
        seed,k = r["seed"],r["key"]
        name = str(seed)+"_"+k+".npz"
        path = folder/name
        check(r["file"]==name and digest(path)==r["sha"],"cache")
        with np.load(path,allow_pickle=False) as f:
            p,lens = f["p"],f["lens"]
        s = validate(p,lens)
        meta = data["groups"][k]
        check(vector_id(p)==r["values"] and p.shape==(meta["targets"],7) and
              len(lens)==meta["rows"] and len(p)==r["targets"],"alignment")
        parts = [np.add.reduceat(-np.log(p),s,axis=0)]
        receipt = {}
        for group,m in GROUPS.items():
            matrix = np.ascontiguousarray(p[:,m])
            y,ns = online(matrix,lens)
            real,a = account(matrix,lens,y)
            parts.append(real)
            receipt[group] = [a[key] for key in ("best","one","marginal","marginal_error",
                                                  "max_regret","min_slack")]
            timings.append(ns)
        scores = np.column_stack(parts)
        np.save(out/(name[:-4]+".npy"),scores,allow_pickle=False)
        if seed!=SEEDS[0] and k in TEST:
            joint += scores
        loss = dict(zip(ALL,scores.sum(axis=0)/len(p),strict=True))
        win = [loss[PROPOSAL]<loss[v] for v in REFS]
        rows.append(dict(seed=seed,key=k,nll=list(loss.values()),proof=receipt,
                         per_sequence=vector_id(scores),wins=list(map(bool,win))))
        print(seed,k,round(loss[PROPOSAL],6),[int(v) for v in win],flush=True)
    np.save(out/"joint.npy",joint,allow_pickle=False)
    save(out/"prefix_results.json",dict(plan=PLAN,streams=digest(identity),rows=rows,refs=REFS,
          names=ALL,proposal=PROPOSAL,share=SHARE,paired=compare(joint),timings_ns=timings,
          script={k:digest(HERE/k) for k in ("prefix_evaluate.py","prefix_kernel.py")},
          settlement=False,production=False))


if __name__=="__main__":
    run(*(Path(s).resolve() for s in sys.argv[1:]))
