"""Alternate exact distance algorithm and independent threshold implementation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.distance import cdist


def check(ok):
    if not ok:
        raise ValueError("MNIST check")


def votes(features, base, digit):
    # All sums of squared differences are <= 784*255**2 < 2**26.
    # This route forms differences first, and sorts the entire neighbor list.
    chunks = []
    for i in range(0,len(features),256):
        distance = cdist(features[i:i+256],base,metric="sqeuclidean")
        check(distance.max() <= 784*255**2 and np.array_equal(distance,distance.astype(np.uint32)))
        indices = np.argsort(distance,axis=1,kind="stable")[:,:7]
        codes = digit[indices]+10*np.arange(len(indices))[:,None]
        chunks.append(np.bincount(codes.ravel(),minlength=10*len(indices)).reshape(-1,10))
    return np.concatenate(chunks)


def loss(counts,truth):
    correct = np.take_along_axis(counts,truth[:,None],axis=1).ravel()
    return (counts*counts).sum(axis=1)+49-14*correct


def run(path):
    report = json.loads((Path(__file__).resolve().parent/"mnist.json").read_bytes())
    check(sha256(path.read_bytes()).hexdigest()==report["corpus_sha256"])
    with np.load(path,allow_pickle=False) as data:
        all_x = np.vstack((data["x_train"][:1300],data["x_test"]))
        known = data["y_train"][:1300].astype(np.int64)
        ans = data["y_test"].astype(np.int64)
    row,col = np.indices((28,28))
    masks = [row<=13,row>13,col<=13,((row^col)&1)==0,np.ones((28,28),dtype=bool)]
    results = [votes(all_x[800:,m],all_x[:800,m],known[:800]) for m in masks]
    head, tail = results[:-1], results[-1]
    initial = np.stack([loss(v[:500],known[800:]) for v in head])
    full = loss(tail[:500],known[800:])
    choices = []
    for i,h in enumerate(head):
        top = h[:500].max(axis=1)
        risk = [np.where(top<=t,full+7,initial[i]).sum() for t in range(-1,8)]
        choices.append(int(np.argmin(risk))-1)
    top = np.stack([v[500:].max(axis=1) for v in head])
    initial = np.stack([loss(v[500:],ans) for v in head])
    full = loss(tail[500:],ans)
    rules = dict(source=[6,5,5,5],split=[6,6,5,5],pooled=[5]*4,
                 fitted_vote=choices,stop=[-1]*4,buy=[7]*4)
    bills = {}
    for name, thresholds in rules.items():
        act = top<=np.asarray(thresholds)[:,None]
        check(sha256(act.astype("u1").tobytes()).hexdigest()==report["decision_digests"][name])
        bills[name] = np.where(act,7+full,initial)
        ref = report["loss"][name]
        check(int(act.sum())==ref["purchase_count"] and int(bills[name].sum())==ref["sum_units"])
    primary = (bills["source"]-bills["split"]).sum(axis=0)
    contrast = report["primary_source_minus_split"]
    check(int(primary.sum())==contrast["sum_units"] and int((primary>0).sum())==contrast["positive"]
          and int((primary<0).sum())==contrast["negative"])
    for j,v in enumerate(("top","bottom","left","checker")):
        gain = (initial[j]-full-7)[top[j]==6]
        check(int(gain.sum())==report["six_votes"][v]["net_units"])
    return {"distance_pairs":5*10500*800,"policies_checked":list(rules),
            "full_sort":True,"matched_all_six_decision_digests":True,
            "fitted_vote":choices,"headline_sum_units":int(primary.sum()),
            "source_sha256":report["corpus_sha256"]}


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
