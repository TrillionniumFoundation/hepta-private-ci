"""Recompute all learner choices on surviving raw rows after locking both receivers."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import batch, features, q24, score
from construct import WIDTH, extend
from construct_eval import check
from construct_fit import digest
from optimizers import infer
from prefix import BASE, DOMAINS, HERE, TEACHERS, load, require

PINS = ("1c1cc6c78de0477ac9bc3f5043c466b35b414143d9bf5164aa4c4982c7a7e94d",
        "464df0726f7d21b16b804660f4cc625857a29ea80ed376837baca9a7fa14d43c")


def locked():
    docs = []
    for i,pin in enumerate(PINS,1):
        raw = (HERE/f"reselect_fit{i}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin, "receiver")
        z = json.loads(raw)
        for d in DOMAINS:
            z[d].pop("ns")
        docs.append(z)
    require(docs[0]==docs[1],"repeat")
    for name,h in docs[0]["code"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==h,"source")
    return docs[0]


def lift(p,cols):
    def expand(w):
        out = np.zeros((BASE,w.shape[1]),dtype=w.dtype)
        out[cols] = w[:-1]
        out[0] = w[-1]
        return out
    return [expand(p[0]),expand(p[1]),p[2]]


def changes(a,b):
    return int(np.count_nonzero(a!=b))


def evaluate(train,test,before,stored,row,t):
    survivor = train.subset((train.source<3) & (train.source!=t) & train.success)
    after = features(survivor.subset(survivor.source<2))
    require(stored[f"{t}_cols"].tolist()==after and
            sha256(bytes(after)).hexdigest()==row["mapped"], "encoder")
    p,q = [[stored[f"{t}_{label}_{k}"] for k in range(3)] for label in ("old","new")]
    require(digest(p)==row["old"] and digest(q)==row["new"], "weights")
    fresh = batch(survivor,after)
    require(len(fresh.y)==row["rows"],"rows")
    _,reference = list(extend(fresh.x.astype(float),np.eye(fresh.actions)[fresh.y],WIDTH))[-1]
    require(digest(reference)==digest(q), "raw reconstruction")
    olddata,newdata = batch(test,before),batch(test,after)
    require(np.array_equal(olddata.sample_keys(),newdata.sample_keys()), "pairing")
    old,new = infer(olddata.x,p),infer(newdata.x,q)
    actual = infer(newdata.x,reference)
    require(np.array_equal(new,actual), "predictions")
    u,v = lift(p,before),lift(q,after)
    hidden = lambda m:set(col.tobytes() for col in m[1].T)
    require(len(hidden(u)&hidden(v))==row["kept"], "semantic identity")
    control = infer(newdata.x,p)
    return dict(encoder_new=row["changed"],stationary=row["stationary"],
                remaining=row["rows"],hidden_overlap=row["kept"],ordered=row["same_place"],
                identical_from_rows=True,rows=len(new),mismatch=changes(old,new),
                misbound=changes(old,control),misbound_to_rebuilt=changes(control,new),
                aligned_q24_equal=all(np.array_equal(q24(a),q24(b))
                                      for a,b in zip(u,v,strict=True)),
                max_aligned_change=max(float(np.abs(a-b).max()) for a,b in zip(u,v,strict=True)),
                by_source={s:changes(old[newdata.teacher==i],new[newdata.teacher==i])
                           for i,s in enumerate(TEACHERS)},
                old=score(olddata,old),new=score(newdata,new),wrong=score(newdata,control))


def main(root,folder):
    fixed = locked()
    report = dict(pins=PINS,program=sha256(Path(__file__).read_bytes()).hexdigest())
    for d in DOMAINS:
        tr = load(root,d,("train",))
        te = load(root,d,("score",))
        with np.load(folder/(d+".npz"),allow_pickle=False) as f:
            store = {k:f[k] for k in f.files}
        cols = check()[d]["columns"]
        report[d] = [evaluate(tr,te,cols,store,fixed[d]["remove"][str(t)],t) for t in range(3)]
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
