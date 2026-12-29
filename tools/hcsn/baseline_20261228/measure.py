"""Frozen comparisons. Lower Brier is better. Every scoring event follows its input prefix."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import resource
import sys
import zlib
import base64
import numpy as np

from .engine import ROOT,HERE,SOURCE,PANELS,PINS,ARMS,FLAGS,Engine,panel,flatten,need,sha,encode,save

LOCK = ROOT/"freeze.json"
BOUND = "hcsn_brier_guard_20261228"
SEED = 61228619
REPEATS = 19
PRIMARY = (("select_plus","renew_plus"),("diagonal_plus","renew_plus"),("select8","renew"),
           ("diagonal","renew"),("select_plus","plain6"),("select_plus","inside"))
LIMITS = dict(brier=.001,accuracy=.005,ece=.005,balanced=.01)
REFS = ("unmodified","inside","projected")


def freeze(source):
    files = [HERE/k for k in ("__init__.py","engine.py","filter.cpp","dense.py","measure.py","oracle.py")]
    files.append(ROOT/"FREEZE.md")
    files += [source.parent/"tools/hcsn"/rel for rel in ("brier_guard_20261228/reduced.py",
        "online_cell_20261228/replay.py","online_cell_20261228/controller.py",
        "standalone_20261228/hcsn.py","renewal_evidence_20261228/runtime.py",
        "renewal_evidence_20261228/program.py")]
    cards = {k:source/BOUND/k/"0.1B.json" for k in PANELS}
    return encode(dict(files={"/".join(p.parts[-3:]):sha(p.read_bytes()) for p in files},
         receipts={k:sha(v.read_bytes()) for k,v in cards.items()},panels=PINS,
         bounds={k:json.loads(v.read_bytes())["artifact_sha256"] for k,v in cards.items()},
         primary=PRIMARY,arms=ARMS,tolerance=LIMITS,flags=FLAGS,seed=SEED,repeats=REPEATS))


def macro(v,labels):
    return np.array([np.mean(v[labels==k],axis=0) for k in sorted(set(labels))])


def metrics(rows,q,keep=None):
    y = 1-np.array([v for s in rows for v in s["y"][8:]])
    p = 1.-q
    need(len(q)==len(y) and np.isfinite(p).all() and (p>=0).all() and (p<=1).all(),"risk")
    if keep is None:
        keep = np.ones(len(p),bool)
    loss = (y-p)**2
    alert = p>.5
    accuracy = alert==y
    bins = np.searchsorted([.05,.1,.2,.5],p,side="right")
    observations,labels = [],[]
    start = 0
    for stream in rows:
        span = slice(start,start+len(stream["y"])-8)
        start = span.stop
        sel = np.flatnonzero(keep[span])+span.start
        if len(sel)==0:
            continue
        errors = np.bincount(bins[sel],weights=(y[sel]-p[sel]),minlength=5)/len(sel)
        observations.append([loss[sel].mean(),accuracy[sel].mean(),*errors])
        labels.append(stream["repo"])
    repo = macro(np.array(observations),np.array(labels))
    avg = repo.mean(axis=0)
    a,f = alert[keep],y[keep].astype(bool)
    tp,fp,fn,tn = [int(v.sum()) for v in (a&f,a&~f,~a&f,~a&~f)]
    recall = tp/(tp+fn) if tp+fn else 0.
    specificity = tn/(tn+fp) if tn+fp else 0.
    return dict(brier=float(avg[0]),accuracy=float(avg[1]),ece=float(abs(avg[2:]).sum()),
                balanced=(recall+specificity)/2,recall=recall,counts=[tp,fp,fn,tn],
                pooled_brier=float(loss[keep].mean()),pooled_accuracy=float(accuracy[keep].mean()),
                events=int(keep.sum()),repos=len(repo)),repo[:,0]


def compare(d,draws):
    means = d[draws].mean(axis=1)
    loo = (d.sum()-d)/(len(d)-1)
    ci = np.quantile(means,[.025,.975])
    return dict(delta=float(d.mean()),worst_loo=float(loo.max()),repo_bootstrap=ci.tolist(),
                wins=int((d < -1.e-10).sum()),losses=int((d>1.e-10).sum()),
                favorable=bool(loo.max()<0 and ci[1]<0 and (d < -1.e-10).sum()>len(d)//2))


def acceptable(row,reference):
    return bool(row["brier"]<=reference["brier"]+LIMITS["brier"] and
                row["accuracy"]>=reference["accuracy"]-LIMITS["accuracy"] and
                row["balanced"]>=reference["balanced"]-LIMITS["balanced"] and
                row["ece"]<=reference["ece"]+LIMITS["ece"])


def summaries(rows,pred):
    groups,losses,subset = {},{},{}
    varying = np.concatenate([np.full(len(s["y"])-8,len(set(s["y"]))>1) for s in rows])
    tail = np.concatenate([np.arange(len(s["y"])-8)>=len(s["y"])-24 for s in rows])
    for name,p in pred.items():
        groups[name],losses[name] = metrics(rows,p)
        subset[name] = {k:metrics(rows,p,mask)[0] for k,mask in (("varying",varying),("last16",tail))}
    labels = sorted({s["repo"] for s in rows})
    n = len(labels)
    draws = np.random.default_rng(SEED).integers(0,n,(20000,n))
    paired = {a+"-minus-"+b:compare(losses[a]-losses[b],draws) for a,b in PRIMARY}
    matched = {base:[name for name,row in groups.items() if acceptable(row,groups[base])]
               for base in ("renew","renew_plus","inside")}
    return dict(groups=groups,per_repo={k:v.tolist() for k,v in losses.items()},names=labels,
                subset=subset,paired=paired,matched=matched)


def archive_refs(bound,source):
    pool = {k:[] for k in REFS+("renew_plus","plain6","ema")}
    for key in PANELS:
        file = bound/key/"0.1B.npz"
        card = json.loads((source/BOUND/key/"0.1B.json").read_bytes())
        need(sha(file.read_bytes())==card["artifact_sha256"] and card["panel"]==PINS[key],"reference pin")
        with np.load(file,allow_pickle=False) as z:
            values = z["experts"]
            pool["projected"].append(z["events"][:,0])
            for i,k in enumerate(("unmodified","inside","renew_plus","plain6","ema")):
                pool[k].append(values[:,i])
    return {k:np.concatenate(v) for k,v in pool.items()}


def run(source,bound,out):
    need(freeze(source)==LOCK.read_bytes(),"unfrozen")
    rows = panel(source)
    out.mkdir(parents=True,exist_ok=False)
    estimator = Engine()
    pred,elapsed = estimator.predict(rows,REPEATS)
    ref = archive_refs(bound,source)
    core_err = {k:float(np.max(abs(pred[k]-ref[k]))) for k in ("renew_plus","plain6","ema")}
    need(max(core_err.values())<1.e-11,"frozen compact replicas")
    for k in REFS:
        pred[k] = ref[k]
    payload = np.stack([pred[k] for k in REFS]).astype("<f4").tobytes()
    need(all(np.array_equal(pred[k],pred[k].astype("<f4")) for k in REFS),"reference width")
    refs = dict(names=REFS,dtype="<f4",cases=len(pred[REFS[0]]),sha=sha(payload),
                zlib=base64.b64encode(zlib.compress(payload,9)).decode("ascii"))
    save(out/"references.json",encode(refs))
    result = summaries(rows,pred)
    result["predictions"] = {k:sha(v.astype("<f8").tobytes()) for k,v in pred.items()}
    result["reference_errors"] = core_err
    result["protocol"] = sha(freeze(source))
    result["collapse"] = {k:float(np.max(abs(pred[k]-pred[v]))) for k,v in
         (("no_cross","diagonal"),("static8","diagonal"),("no_cross_plus","diagonal_plus"))}
    need(max(result["collapse"].values())<1.e-12,"binary collapse failed")
    need(freeze(source)==LOCK.read_bytes(),"source drift")
    save(out/"summary.json",encode(result))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    need(peak<650000,"RSS")
    save(out/"timing.json",encode(dict(arm=elapsed,rss_kib=int(peak),compiler=estimator.version,
         binary=estimator.binary,rounds=REPEATS,updates=sum(len(s["y"])-1 for s in rows),
         numpy=np.__version__,python=sys.version.split()[0],threads=os.getenv("OPENBLAS_NUM_THREADS"))))
    print(result["paired"])


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--source",type=Path,default=SOURCE)
    p.add_argument("--bound",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--freeze",action="store_true")
    a = p.parse_args()
    if a.freeze:
        need(a.bound is None and a.out is None,"freeze only")
        print(save(LOCK,freeze(a.source)))
    else:
        need(a.bound is not None and a.out is not None,"paths")
        run(a.source,a.bound,a.out)
