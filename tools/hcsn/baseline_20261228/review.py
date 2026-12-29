"""Replay all native probabilities and independently re-score the primary comparisons."""
from argparse import ArgumentParser
import base64
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import zlib
import numpy as np

from .engine import Engine,ROOT,SOURCE,ARMS,need,sha,panel,encode
from .measure import LOCK,PRIMARY,REFS,SEED,freeze,summaries,metrics,archive_refs
from .oracle import forecast,witness

PIN = "f383c19c529ac126bd2773432fbd472522dc2f19a37b06162590907da336a7b1"


def read_reference(data):
    ref = json.loads((data/"references.json").read_bytes())
    raw = zlib.decompress(base64.b64decode(ref["zlib"],validate=True))
    need(sha(raw)==ref["sha"] and ref["dtype"]=="<f4" and tuple(ref["names"])==REFS,"reference archive")
    a = np.frombuffer(raw,"<f4").reshape(len(REFS),7955)
    return dict(zip(REFS,a.astype(float),strict=True))


def score(rows,preds,summary):
    by_repo = Counter(s["repo"] for s in rows)
    weights = []
    truth = []
    for r in rows:
        y = r["y"][8:]
        weights.extend([Fraction(1,len(by_repo)*by_repo[r["repo"]]*len(y))]*len(y))
        truth.extend(y)
    need(sum(weights)==1,"macro mass")
    y = np.array(truth)
    w = np.array(weights,dtype=np.longdouble)
    peaks = []
    for key,v in preds.items():
        p = v.astype(np.longdouble)
        got = summary[key]
        alert = p<.5
        closeness = abs(np.dot(w,(p-y)**2)-got["brier"])
        accuracy = np.sum(w[np.equal(~alert,y)])
        hit = int((alert&(y==0)).sum())
        misses = int((~alert&(y==0)).sum())
        fp = int((alert&(y==1)).sum())
        tn = int((~alert&(y==1)).sum())
        balanced = .5*(hit/(hit+misses)+tn/(tn+fp))
        ece = np.longdouble(0)
        risk = 1.-v
        for lower,upper in zip((0.,.05,.1,.2,.5),(.05,.1,.2,.5,2.),strict=True):
            mask = (risk>=lower)&(risk<upper)
            ece += abs(np.dot(w[mask],p[mask]-y[mask]))
        need([hit,fp,misses,tn]==got["counts"],"counts")
        peaks.extend([closeness,abs(ece-got["ece"]),abs(accuracy-got["accuracy"]),
                      abs(balanced-got["balanced"])])
    need(max(peaks)<1.e-12,"secondary metrics")
    return float(max(peaks))


def audit(source,data,bound,dense):
    need(freeze(source)==LOCK.read_bytes() and sha(LOCK.read_bytes())==PIN,"freeze")
    summary = json.loads((data/"summary.json").read_bytes())
    need(summary["protocol"]==PIN,"summary pin")
    records = panel(source)
    calc = Engine()
    native,_ = calc.predict(records,1)
    analytical = [forecast(r["y"]) for r in records]
    gaps = {k:float(np.max(abs(np.concatenate([d[k] for d in analytical])-p))) for k,p in native.items()}
    need(max(gaps.values())<1.e-11,"independent recurrences")
    for name,p in native.items():
        need(sha(p.astype("<f8").tobytes())==summary["predictions"][name],"native hash "+name)
    refs = read_reference(data)
    if bound:
        pinned = archive_refs(bound,source)
        need(all(np.array_equal(pinned[k],refs[k]) for k in refs),"prior archive")
    all_preds = {**native,**refs}
    for k,p in refs.items():
        need(sha(p.astype("<f8").tobytes())==summary["predictions"][k],"original references")
    results = summaries(records,all_preds)
    need(all(summary[k]==v for k,v in results.items()),"all aggregate reports")
    checks = dict(native_values=len(native)*7955,oracle_errors=gaps,reference_values=len(refs)*7955,
                  max_secondary_error=score(records,all_preds,results["groups"]),
                  off_diagonal_commutator=witness())
    meta = json.loads((data/"dense.json").read_bytes())
    stored = json.loads((data/"dense_scores.json").read_bytes())
    runs = {}
    for name in ("inside","unmodified"):
        raw = zlib.decompress(base64.b64decode(stored[name],validate=True))
        need(sha(raw)==meta["hashes"][name],"dense hash")
        if dense:
            with np.load(dense,allow_pickle=False) as archive:
                need(raw==archive[name].tobytes(),"fresh dense replay differs")
        p = np.frombuffer(raw,dtype="<f4")
        mismatch = int(np.count_nonzero((p<.5)!=(refs[name]<.5)))
        runs[name] = dict(metrics=metrics(records,p)[0],changed=mismatch,
                          error=float(np.max(abs(p-refs[name]))))
    checks["full"] = runs
    return checks


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--source",type=Path,default=SOURCE)
    p.add_argument("--data",type=Path,default=ROOT)
    p.add_argument("--bound",type=Path)
    p.add_argument("--dense",type=Path)
    print(encode(audit(**vars(p.parse_args()))).decode(),end="")
