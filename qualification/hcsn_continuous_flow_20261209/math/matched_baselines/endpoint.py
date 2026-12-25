"""Post-fit endpoint collisions and a paired orientation test on digit trajectories."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import audit
import numpy as np
from scipy.special import xlogy,logsumexp
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import hx_sequence.network as hx
SEEDS = [123,456,789]
NAMES = tuple(audit.MODELS)+hx.names


def oracle(y,group_ids):
    counts = np.bincount(10*group_ids+y,minlength=(int(group_ids.max())+1)*10).reshape(-1,10)
    counts = counts[counts.sum(1)>0]
    length = counts.sum(1)
    cap = counts.max(1)
    diff_pairs = np.sum(length**2-(counts**2).sum(1))//2
    lower = -np.sum(xlogy(counts,counts/length[:,None]))/len(y)
    return dict(samples=len(y),groups=len(length),max_correct=int(cap.sum()),
                max_accuracy=float(cap.sum()/len(y)),min_mean_ce=float(lower),
                disagreeing_label_pairs=int(diff_pairs))


def prepare(x,y):
    raw = np.rint(50.*(x+1)).astype(np.uint8)
    assert np.array_equal(raw.astype(float)/50.-1.,x)
    cols = {"first":raw[:,0],"last":raw[:,-1],"both":raw[:,[0,-1]].reshape(-1,4)}
    groups,stats = {},{}
    for tag,obs in cols.items():
        _,key = np.unique(obs,axis=0,return_inverse=True)
        key = key.ravel()
        counts = np.bincount(10*key+y).astype(np.int64)
        counts = np.pad(counts,(0,(-len(counts))%10)).reshape(-1,10)
        bad = np.count_nonzero(counts,axis=1)>1
        mask = bad[key]
        assert mask.any()
        keep = [np.flatnonzero(key==i) for i in np.flatnonzero(bad)]
        stats[tag] = dict(all=oracle(y,key),conflict=oracle(y[mask],key[mask]))
        groups[tag] = (mask,keep)
    return stats,groups


def infer(name,w,x):
    pieces = []
    for pos in range(0,len(x),256):
        b = x[pos:pos+256]
        if name in audit.MODELS:
            pieces.append(audit.forward(name,w,b)[0])
        else:
            pieces.append(hx.forward(b,w,hx.names.index(name))[0])
    result = np.concatenate(pieces)
    assert np.isfinite(result).all()
    return result


def paired(z,other,y,groups):
    winner, changed = z.argmax(1),other.argmax(1)
    correct = winner==y
    prob = np.exp(z.max(1)-logsumexp(z,axis=1))
    other_prob = np.exp(other.max(1)-logsumexp(other,axis=1))
    difference = prob-other_prob
    wins,ties = np.sum(difference>1.e-12),np.sum(abs(difference)<=1.e-12)
    out = dict(n=len(y),correct=int(correct.sum()),
               reversed_interior_correct=int(np.sum(changed==y)),
               top1_changed=int(np.sum(winner!=changed)),
               orientation_correct=int(wins),orientation_ties=int(ties),
               orientation_rate=float((wins+.5*ties)/len(y)))
    for tag,(mask,keep) in groups.items():
        losses = logsumexp(z[mask],axis=1)-z[mask,y[mask]]
        count, total = 0,0
        for g in keep:
            yy = y[g]
            achieved = correct[g]
            majority = np.bincount(yy).max()
            count += int(achieved.sum()>majority)
            a = np.bincount(yy[achieved])
            total += int((a.sum()**2-(a*a).sum())//2)
        out[tag] = dict(n=int(mask.sum()),correct=int(correct[mask].sum()),
                        accuracy=float(correct[mask].mean()),mean_ce=float(losses.mean()),
                        exceeds_group_cap=count,recovered_diff_label_pairs=total)
    return out


def main(data,baseline,hx_fit,out,pins):
    file = HERE/"ENDPOINT_MANIFEST.json"
    assert audit.digest(file)==pins
    for k,v in audit.read(file)["files"].items():
        assert audit.digest(HERE/k)==v,k
    out.mkdir(parents=True,exist_ok=False)
    available = os.sched_getaffinity(0)
    other = available-{6}
    os.sched_setaffinity(0,{min(other or available)})
    hx.setup()
    prior = {}
    for k,root in (("base",baseline),("hx",hx_fit)):
        detail = audit.read(root/"RESULT.json")
        for f,h in detail["evidence"].items():
            assert audit.digest(root/f)==h
        prior[k] = audit.digest(root/"RESULT.json")
    x,y,s = audit.load_data(data)
    results = dict(prior=prior,manifest=pins,parts={},maximum_logit_error=0.,
                   retained_predictions=0)
    scores = {}
    for index,part in enumerate(("validation","public"),start=1):
        mask = s==index
        X,Y = x[mask],y[mask]
        changed = X.copy()
        changed[:,1:-1] = X[:,-2:0:-1]
        assert np.array_equal(changed[:,[0,-1]],X[:,[0,-1]])
        assert np.array_equal(changed[:,-2:0:-1],X[:,1:-1])
        oracle_data,groups = prepare(X,Y)
        report = dict(limits=oracle_data,models={},
                      unchanged_inputs=int(np.all(changed==X,axis=(1,2)).sum()))
        for root,models in ((baseline,tuple(audit.MODELS)),(hx_fit,hx.names)):
            with np.load(root/"WEIGHTS.npz",allow_pickle=False) as weights, \
                 np.load(root/"SCORES.npz",allow_pickle=False) as old:
                for name in models:
                    for seed in SEEDS:
                        key = f"{name}_{seed}"
                        prefix = key+"_updates_"
                        params = {a[len(prefix):]:weights[a] for a in weights.files if a.startswith(prefix)}
                        cur = infer(name,params,X)
                        observed = old[key+"_updates"][mask]
                        err = float(abs(cur-observed).max())
                        assert err<1e-8,(key,part,err)
                        assert np.array_equal(observed.argmax(1),cur.argmax(1))
                        results["retained_predictions"] += len(X)
                        results["maximum_logit_error"] = max(results["maximum_logit_error"],err)
                        after = infer(name,params,changed)
                        scores[key+"_"+part] = after
                        report["models"][key] = paired(cur,after,Y,groups)
        results["parts"][part] = report
    np.savez_compressed(out/"REVERSED.npz",**scores)
    results["reversed_sha256"] = audit.digest(out/"REVERSED.npz")
    with (out/"RESULT.json").open("x") as f:
        json.dump(results,f,indent=2,allow_nan=False)
    print(audit.digest(out/"RESULT.json"))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for f in ("data","base","hx","out"):
        ap.add_argument(f,type=Path)
    ap.add_argument("--manifest",required=True)
    args=ap.parse_args()
    with threadpool_limits(limits=1):
        main(args.data,args.base,args.hx,args.out,args.manifest)

