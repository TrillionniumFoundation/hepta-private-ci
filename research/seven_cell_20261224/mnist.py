"""External four-view confirmation. The only test-label access follows every action."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

import views
from writers import Kernel, ensure, SCALE, PRICE
from live_roles import Roles

DIGEST = "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"


def classify(base, classes, query, mask):
    x = base[:,mask].astype(np.float64)
    y = query[:,mask].astype(np.float64)
    xt = x.T.copy()
    sq = (x*x).sum(axis=1)
    hist = []
    integer_checks = 0
    for i in range(0,len(y),500):
        sub = y[i:i+500]
        d = (sub*sub).sum(axis=1)[:,None]+sq-2*(sub@xt)
        # At most 784*255**2 per dot, all integer operations exact in float64.
        ensure(np.array_equal(d, d.astype(np.int64)) and d.min()>=0, "distance range")
        direct = ((x.astype(np.int64)-sub[0].astype(np.int64))**2).sum(axis=1)
        ensure(np.array_equal(d[0],direct), "direct integer distance")
        integer_checks += len(direct)
        ranks = d.astype(np.int64)*800+np.arange(800)
        idx = np.argpartition(ranks,6,axis=1)[:,:7]
        hist.append(np.eye(10,dtype=np.int64)[classes[idx]].sum(axis=1))
    return np.concatenate(hist), integer_checks


def contrast(a,b):
    x = (a-b).sum(axis=0)
    cluster = x/(4*98)
    mean = float(cluster.mean())
    radius = 1.96*float(cluster.std(ddof=1))/math.sqrt(len(x))
    return {"mean":mean,"descriptive_95":[mean-radius,mean+radius],
            "positive":int((x>0).sum()),"negative":int((x<0).sum()),"ties":int((x==0).sum()),
            "sum_units":int(x.sum())}


def study(dataset, folder):
    ensure(sha256(dataset.read_bytes()).hexdigest()==DIGEST,"fixed MNIST input")
    roles = Roles(folder)
    kernel = Kernel(folder)
    fit = views.Fit(folder/"credit.so")
    row,col = np.indices((28,28))
    masks = [m.ravel() for m in (row<14,row>=14,col<14,(row+col)%2==0)]
    all_pixels = np.ones(784,dtype=bool)
    ensure(all(m.sum()==392 for m in masks), "half")
    with np.load(dataset,allow_pickle=False) as ds:
        x = ds["x_train"]
        y = ds["y_train"]
        q = ds["x_test"]
        ensure(x.shape==(60000,28,28) and y.shape==(60000,) and q.shape==(10000,28,28), "archive")
        base = x[:800].reshape(800,-1)
        inputs = np.concatenate((x[800:1300],q)).reshape(-1,784)
        checks = 0
        partial = []
        for mask in masks:
            hist,n = classify(base,y[:800],inputs,mask)
            partial.append(hist)
            checks += n
        partial = np.stack(partial)
        full_fit,n = classify(base,y[:800],inputs[:500],all_pixels)
        checks += n
        chosen,gates = views.policies(fit,partial,full_fit,y[800:1300],PRICE)
        cheap = partial[:,500:]
        encoded = np.stack([roles.perceive(v) for v in cheap])
        top = encoded>>30
        actions = {}
        for name,cutoffs in (("source",[6,5,5,5]),("split",[6,6,5,5]),("pooled",[5]*4)):
            thresholds = np.asarray(cutoffs)[:,None]
            ref = top<=thresholds
            # Map the declared vote threshold to a one-unit-surplus purchase signal.
            table = ((np.arange(8)<=thresholds)*(PRICE+1)*SCALE).astype(np.int64)
            decision,_ = kernel.decisions(table[np.arange(4)[:,None],top])
            ensure(np.array_equal(ref,decision), "control mismatch")
            actions[name] = decision.astype(bool)
        actions.update(stop=gates[0], buy=gates[1], fitted_vote=gates[3], selected=gates[-1])
        ensure(np.array_equal(actions["split"]^actions["source"],
               (np.arange(4)[:,None]==1)&(top==6)), "split region")
        for gate in actions.values():
            gate.setflags(write=False)
        action_digest = {k:sha256(v.astype("u1").tobytes()).hexdigest() for k,v in actions.items()}
        # No test-label access or full-view test classification above this point.
        full,n = classify(base,y[:800],inputs[500:],all_pixels)
        checks += n
        truth = ds["y_test"].astype(np.int64)
    low = np.stack([roles.score(w,truth) for w in encoded])
    high = roles.score(roles.perceive(full),truth)
    ensure(np.array_equal(low,views.loss(cheap,truth)) and np.array_equal(high,views.loss(full,truth)),
           "scoring")
    bills = {k:np.where(v,high+PRICE,low) for k,v in actions.items()}
    summary = {k:{"purchase_count":int(v.sum()),"mean":float(bills[k].mean()/98),
                  "sum_units":int(bills[k].sum()),"split_minus_control":contrast(bills["split"],bills[k])}
               for k,v in actions.items()}
    primary = contrast(bills["source"],bills["split"])
    by_view = {}
    for i,name in enumerate(views.MASKS):
        gains = (low[i]-high-PRICE)[top[i]==6]
        by_view[name] = dict(n=len(gains), net_units=int(gains.sum()),
                             positive=int((gains>0).sum()),negative=int((gains<0).sum()))
    ensure(primary["sum_units"]==by_view["bottom"]["net_units"], "sum")
    return {"corpus_sha256":DIGEST,"views":4,"examples":10000,"price":PRICE,"exemplars":800,
            "checked_integer_distances":checks,"decision_digests":action_digest,
            "classifier_audit":{"half_train":2000,"full_train":500,"half_test":40000,"full_test":10000},
            "native":{"validation":dict(roles.counts),"fixed_rule_gate":kernel.calls,
                      "calibration_steps":fit.calls,"kernel_sha256":{k:roles.digest[k] for k in
                                                                   ("PERC","VERIFY","CTRL","LEARN")}},
            "selected":views.NAMES[chosen[1]],"primary_source_minus_split":primary,
            "supports_split":primary["descriptive_95"][0]>0,"six_votes":by_view,"loss":summary,
            "adoption":False}


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2,allow_nan=False))
