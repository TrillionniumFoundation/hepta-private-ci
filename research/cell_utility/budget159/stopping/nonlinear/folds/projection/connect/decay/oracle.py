"""Posterior upper bound when the same setting is used for an entire task fold."""
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = ("correct","selected","exact")
REF = ("base","main","bp2","bp3")


def frontier(folds,required,n):
    count = 0
    feasible = 0
    best = [None]*3
    examples = [None]*3
    for policy in product(range(n),repeat=len(folds)):
        values = [sum(f[i][k] for f,i in zip(folds,policy,strict=True)) for k in range(3)]
        ok = [x>=y for x,y in zip(values,required,strict=True)]
        count += 1
        feasible += all(ok)
        for k in range(3):
            if all(ok[:k]+ok[k+1:]) and (best[k] is None or values[k]>best[k]):
                best[k] = values[k]
                examples[k] = dict(policy=policy,values=values)
    return dict(required=required,count=count,feasible=feasible,best=best,witness=examples)


def inspect(doc,old):
    req = [max(old["all"][z][k] for z in REF)+(k!="correct") for k in KEYS]
    folds = [[[f["p"+str(i)][k] for k in KEYS] for i in range(9)] for f in doc["folds"]]
    if len(folds)!=5:
        raise ValueError("incomplete folds")
    for i in range(9):
        if [sum(f[i][k] for f in folds) for k in range(3)]!=[doc["all"]["p"+str(i)][k] for k in KEYS]:
            raise ValueError("counts do not reconcile")
    return frontier(folds,req,9)


if __name__=="__main__":
    d = json.loads((HERE/"decay_eval.json").read_bytes())
    b = json.loads((HERE.parent/"longer/three_eval.json").read_bytes())
    print(json.dumps({k:inspect(d[k],b[k]) for k in ("retail","airline")},sort_keys=True,indent=2))
