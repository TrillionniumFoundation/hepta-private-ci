"""Reopen both fit locks before reading unseen dialogue splits."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from dialogue_data import HERE, fingerprint, make, record, require
from dialogue_fit import digest
from dialogue_model import predict, structure

FITS = ("de4920e211e212aabd91ecb03efb8bd8dd9b6ba39100e03ce5927d9077941248",
        "279f243af233f7fb6a93b59728fbddf00dd9c0349603412e259326807376ffba")
COMPARISONS = (("joint","shared"),("construct","bp"),("links","route_pooled"))


def reopen(archive):
    docs = []
    for i,pin in enumerate(FITS,1):
        raw = (HERE/f"dialogue_fit{i}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin, "fit version")
        doc = json.loads(raw)
        doc.pop("ns")
        docs.append(doc)
    require(docs[0]==docs[1],"repeats")
    for f,v in doc["code"].items():
        require(sha256((HERE/f).read_bytes()).hexdigest()==v, "code")
    models = {}
    with np.load(archive,allow_pickle=False) as data:
        for k,meta in doc["methods"].items():
            params = [data[f"{k}_{i}"] for i in range(len(meta["digest"]))]
            require(digest(params)==meta["digest"],"weights")
            models[k] = params,meta["threshold"]
    return models


def ceiling(x,y):
    _,groups = np.unique(np.packbits(x,axis=1),axis=0,return_inverse=True)
    p = np.bincount(groups,weights=y).astype(int)
    n = np.bincount(groups,weights=1-y).astype(int)
    pos,neg = int(p.sum()),int(n.sum())
    numerator = int(np.maximum(p*neg,n*pos).sum())
    return dict(unique=len(n),conflict=int(((p>0)&(n>0)).sum()),
                min_errors=int(np.minimum(p,n).sum()),numerator=numerator,denominator=2*pos*neg,
                balanced=numerator/(2*pos*neg))


def rates(y,p):
    require(len(y)==len(p) and np.array_equal((y==1).astype(int),y),"binary")
    tp = int((p & (y==1)).sum())
    fp = int((p & (y==0)).sum())
    pos = int(y.sum())
    neg = len(y)-pos
    require(pos*neg>0,"positives and negatives")
    return dict(n=len(y),positive=pos,hit=tp,false_call=fp,miss=pos-tp,skip=neg-fp,
                balanced=.5*(tp/pos+1-fp/neg),accuracy=(tp+neg-fp)/len(y),
                precision=tp/(tp+fp) if tp+fp else None,recall=tp/pos)


def trials(y,p,groups):
    require(np.array_equal(np.unique(groups),np.arange(groups.max()+1)) and
            (np.diff(groups)>=0).all(),"consecutive")
    lengths = np.bincount(groups)
    starts = np.cumsum(lengths)-lengths
    matched = lengths.copy()
    errors = np.flatnonzero(y!=p)
    np.minimum.at(matched,groups[errors],errors-starts[groups[errors]])
    return dict(total=len(lengths),perfect=int((matched==lengths).sum()),
                missed_some=len(np.unique(groups[(y==1)&~p])),prefix_sum=int(matched.sum()),
                prefix_average=float(matched.mean()))


def bootstrap(y,groups,estimates):
    n = len(np.unique(groups))
    plus = np.bincount(groups,weights=y)
    minus = np.bincount(groups)-plus
    summary = [plus,minus]
    for rule,base in COMPARISONS:
        diff = estimates[rule].astype(int)-estimates[base].astype(int)
        summary += [np.bincount(groups,weights=diff*y),
                    np.bincount(groups,weights=-diff*(1-y))]
    matrix = np.stack(summary,axis=1)
    rng = np.random.default_rng(5282026)
    draws = []
    for _ in range(20):
        ids = rng.integers(n,size=(100,n))
        reduced = np.stack([np.bincount(r,minlength=n) for r in ids])@matrix
        require((reduced[:,:2]>0).all(),"degenerate")
        draws.append(.5*(reduced[:,2::2]/reduced[:,0:1]+reduced[:,3::2]/reduced[:,1:2]))
    draws = np.vstack(draws)
    out = {}
    for i,(rule,base) in enumerate(COMPARISONS):
        delta = rates(y,estimates[rule])["balanced"]-rates(y,estimates[base])["balanced"]
        lo,hi = np.quantile(draws[:,i],[.025,.975])
        out[rule] = dict(base=base,delta=delta,draws=len(draws),lower=float(lo),upper=float(hi))
    return out


def score(panel,models):
    x,y = panel.x,panel.y
    pred = {"always_call":np.ones(len(y),bool),"always_skip":np.zeros(len(y),bool)}
    for k,(p,t) in models.items():
        values = predict(k,p,panel)
        require(np.isfinite(values).all() and values.shape==y.shape,"readout")
        pred[k] = values>=t/100
    groups = panel.group
    seen = panel.known.astype(bool)
    anchor = panel.source>=0
    caps = dict(short=ceiling(structure(x),y),full=ceiling(x,y))
    rows = {}
    for k,z in pred.items():
        total = rates(y,z)
        if k not in ("wide","oracle"):
            bound = caps["short" if k=="structure" else "full"]["balanced"]
            require(total["balanced"]<=bound+1e-10, "observable limit")
        rows[k] = dict(all=total,seen=rates(y[seen],z[seen]),unseen=rates(y[~seen],z[~seen]),
                       first_known=rates(y[anchor],z[anchor]),first_unseen=rates(y[~anchor],z[~anchor]),
                       dialogues=trials(y,z,groups),
                       choices=sha256(np.packbits(z).tobytes()).hexdigest())
    return dict(caps=caps,methods=rows,paired=bootstrap(y,groups,pred))


def main(root,archive):
    models = reopen(archive)
    panel = make(root,"test")
    results = score(panel,models)
    results.update(fits=FITS,inputs=fingerprint(record(panel)),
                   evaluator=sha256(Path(__file__).read_bytes()).hexdigest(),
                   control=sha256((HERE/"DIALOGUE_CONTROL.md").read_bytes()).hexdigest())
    print(json.dumps(results,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
