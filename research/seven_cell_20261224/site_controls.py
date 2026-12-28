"""Exploratory comparisons after seeing the site result. No change to selection."""
import numpy as np
from pathlib import Path
import json
import sys

from room_data import check,digest,encode
from site_data import FRONTIER,N,label,raw,read
from site_native import bound,Q


def matrix(rows):
    # Only the same six channels. No light, sound, PIR, outcomes or lookahead.
    return np.array([r["values"] for r in rows],dtype=np.float64)/349524


def fit(x,y):
    center = x.mean(axis=0)
    a = x-center
    w = np.linalg.solve(a.T@a+np.eye(a.shape[1]),a.T@(y-y.mean()))
    return lambda b: np.clip((b-center)@w+y.mean(),0,1)


def controls(view):
    pre = view/"prefix"
    groups = ("a1","a2")
    x = np.concatenate([matrix(bound(pre,k+".json")) for k in groups])
    y = np.concatenate([bound(pre,k+"_outcomes.json") for k in groups])
    t = matrix(bound(view/"test_features","c.json"))
    values = {"zero":np.zeros(len(t))}
    for key,left in (("all",0),("recent",128)):
        a,b = x[left:],y[left:]
        values[key+"_freq"] = np.full(len(t),(b.sum()+1)/(len(b)+2))
        values[key+"_last"] = fit(a[:,-1],b)(t[:,-1])
        values[key+"_mean"] = fit(a.mean(axis=1),b)(t.mean(axis=1))
        def trajectory(z):
            return np.column_stack((z.mean(axis=1),z[:,-1]-z[:,0]))
        values[key+"_trend"] = fit(trajectory(a),b)(trajectory(t))
    return {k:np.rint(v*Q).astype(np.int64).tolist() for k,v in values.items()}


def loss(pred,y):
    check(len(pred)==len(y),"compare")
    a = sum((v-Q*k)**2 for v,k in zip(pred,y,strict=True))
    return dict(q48=a,brier=a/(len(y)*Q**2),positive=sum(2*v>=Q for v in pred),
                mean=sum(pred)/(Q*len(y)),digest=digest(encode(pred)))


def run(view,held,archive):
    values = controls(view)
    old = read(held/"cold0"/"predictions.json")
    for j,k in enumerate(("gradient","box","half","frequency"),1):
        values[k] = [r[j] for r in old]
    check(values["frequency"]==values["all_freq"],"same prevalence")
    data = raw(archive)
    target = [label(data[i+16]) for i in range(FRONTIER,N-16,17)]
    prevalence = {k:sum(bound(view/"prefix",k+"_outcomes.json")) for k in ("a1","b1","a2","b2")}
    prevalence["c"] = sum(target)
    return dict(exploratory=True,positive_by_split=prevalence,
                scores={k:loss(v,target) for k,v in values.items()})


if __name__=="__main__":
    print(json.dumps(run(*(Path(a) for a in sys.argv[1:])),indent=2,sort_keys=True))
