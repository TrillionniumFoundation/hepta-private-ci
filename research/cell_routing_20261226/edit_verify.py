"""Recompute the same panels independently using LAPACK and exact rank witnesses."""
import collections
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from edit_input import dataset,projected
from prefix import HERE,require
from talk_eval import score
from talk_stream import spread

ONE = 2**24
SOURCES = ("NATIVE_EDIT_PLAN.md","neuron_files.json","mentor_probe.rs","edit_input.py",
           "edit_verify.py","talk_eval.py","dialogue_data.py","talk_sources.json")


def augmented_rank(values):
    # An integer minor nonzero mod 65521 is a nonzero integer.
    p = 65521
    x = values.astype(np.int64)%p
    require(np.array_equal(values.astype(np.int64),values),"integer certificate")
    k = 0
    for j in range(x.shape[1]):
        leads = np.flatnonzero(x[k:,j])
        if not len(leads):
            continue
        t = k+leads[0]
        x[[k,t]] = x[[t,k]]
        x[k,j:] = x[k,j:]*pow(int(x[k,j]),-1,p)%p
        x[k+1:,j:] = (x[k+1:,j:]-np.outer(x[k+1:,j],x[k,j:]))%p
        k += 1
    return k


def summary(panels):
    return {k:spread([row[k] for row in panels]) for k in panels[0]} if panels else None


def report(z,labels,groups,train,hold):
    v = score(z[hold],labels[hold],groups[hold])
    return dict(false_call=v[0],miss=v[1],balanced=v[2],perfect=v[3],
                train_errors=int(np.sum(z[train]!=labels[train])))


def paired(a,b):
    delta = [x["balanced"]-y["balanced"] for x,y in zip(a,b,strict=True)]
    return dict(delta=spread(delta),better=sum(d>0 for d in delta),
                worse=sum(d<0 for d in delta),same=sum(d==0 for d in delta))


def rounded(x,delta):
    p = np.stack([-delta,delta])
    p[:,-1] += .5
    weight = np.rint(p*ONE).astype(np.int64)
    require(np.max(np.abs(weight))<=8*ONE,"candidate parameter range")
    scores = x@weight.T
    require(np.max(np.abs(scores))<=8*ONE,"candidate output range")
    return scores[:,1]>=scores[:,0]


def check(raw,dim,count,u,full_gram,y,g,orders):
    all_scores = {k:[] for k in ("edit","ridge","words","always")}
    accepted = []
    reasons = collections.Counter()
    certificates = []
    flips = [0,0]
    norms,residuals,ranks = [],[],[]
    sizes = []
    numerical = []
    require(len(raw)==len(orders),"orders")
    for order_id,(o,r) in enumerate(zip(orders,raw,strict=True)):
        require((r["dim"],r["count"],r["order"])==(dim,count,order_id),"order metadata")
        train = np.concatenate([np.flatnonzero(g==j) for j in o[:count]])
        hold = ~np.isin(g,o[:count])
        n = len(train)
        sizes.append(n)
        require(n==r["n"] and n+hold.sum()==len(y) and not hold[train].any(),"partition")
        bits = np.array(r["decisions"])
        require(bits.shape==y.shape and np.all((bits>=0)&(bits<16)),"no range fallback")
        z = [((bits>>j)&1).astype(bool) for j in range(4)]
        for k in range(2):
            flips[k] += int((z[2*k]!=z[2*k+1]).sum())
        a = u[train]
        b = y[train]-.5
        # Independent ridge as a primal over features, instead of the Rust dual over rows.
        c = np.linalg.solve(a.T@a+4*np.eye(a.shape[1]),a.T@b)
        require(np.array_equal(rounded(u,c),z[2]),"ridge decision")
        # For the unprojected words, the intercept is included in the kernel.
        gram = full_gram[:,train]
        w = np.linalg.solve(gram[train]+4*np.eye(n),b)
        zz = gram@w>=0
        for k,v in zip(all_scores,(z[0],z[2],zz,np.ones(len(y),bool)),strict=True):
            all_scores[k].append(report(v,y,g,train,hold))
        reasons[r["rejected"] or "accepted"] += 1
        if r["rejected"]:
            require(z[0].all() and z[1].all(),"neutral rejection")
            design = np.column_stack([a,y[train]])
            rank = augmented_rank(design)
            require(rank==dim+2,"no inconsistency certificate")
            certificates.append(rank)
            continue
        c,_,rank,_ = np.linalg.lstsq(a,b,rcond=1e-12)
        require(rank==r["rank"] and np.array_equal(rounded(u,c),z[0]),"edit decision")
        norm = np.sqrt(2.)*np.linalg.norm(c)
        err = max(abs(norm-r["norm"]),np.max(np.abs(a@c-b)))
        require(err<1e-9 and r["norm"]<=8 and r["residual"]<1e-9,"minimum edit witness")
        numerical.append(err)
        accepted.append(all_scores["edit"][-1])
        ranks.append(int(rank))
        norms.append(r["norm"])
        residuals.append(r["residual"])
    scores = {k:summary(v) for k,v in all_scores.items()}
    return dict(scores=scores,accepted=summary(accepted),reasons=dict(reasons),
                train_rows=spread(sizes),augmented_full_rank=len(certificates),
                max_check_error=max(numerical,default=None),rank=spread(ranks),
                norm=spread(norms),residual=spread(residuals),flips=flips,
                edit_vs_ridge=paired(all_scores["edit"],all_scores["ridge"]),
                projection=paired(all_scores["ridge"],all_scores["words"]))


def main(root,artifact):
    raw = artifact.read_bytes()
    rows = json.loads(raw)
    x,y,g,orders = dataset(root)
    gram = (x@x.T).toarray()
    require(len(rows)==768,"case count")
    panels = {}
    for d in (64,256):
        z = np.column_stack([projected(x,d),np.ones(len(g),np.int64)])
        for count in (8,32,64):
            subset = [r for r in rows if (r["dim"],r["count"])==(d,count)]
            panels[f"{d}_{count}"] = check(subset,d,count,z,gram,y,g,orders)
    files = {k:hashlib.sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCES}
    out = dict(panels=panels,sources=files,receipt=hashlib.sha256(raw).hexdigest(),
               cases=len(rows),positions_per_case=len(y))
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(s) for s in sys.argv[1:]))
