"""All directed policy replacements for two fixed sets, paired by request, including strict losses."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json
import sys

import numpy as np

from desk_fosd import Native,SCORES,check,encode,limit
from desk_languages import EXPECTED,NAMES,episodes,stamp
from desk_multi_sdk import load
from desk_panel import body,digest

K = (0,1,46,230,461,1152,2304,4608)
SCORE = np.asarray(SCORES,dtype=np.int64)


def payoffs(root):
    names,table = load(root)
    witness = json.loads((root/"desk_langrun.json").read_bytes())
    check(witness["inputs"]==digest([names,table]) and witness["catalog"]==stamp(),"controller identity")
    readout = np.asarray(table,dtype=np.uint8)
    paths = list(episodes())
    value = np.zeros((len(table),len(paths)),dtype=np.int64)
    armed = np.ones_like(value,dtype=bool)
    for t in range(5):
        ids = np.asarray([path[t] if len(path)>t else 0 for path in paths])
        commands = readout[:,ids]
        expected = np.asarray(EXPECTED,dtype=np.uint8)[ids]
        right = (commands==expected)
        value-=armed & (commands!=4)
        value+=100*(armed & right & (commands==4))
        armed &= right & (commands!=4)
    check(not armed.any(),"unfinished state")
    valid = (value>0).sum(axis=1)
    calls = valid*100-value.sum(axis=1)
    check([[len(paths),int(w),int(c)] for w,c in zip(valid,calls,strict=True)]==witness["cases"],
          "aggregate consistency")
    ids = np.searchsorted(SCORE,value)
    check(np.array_equal(SCORE[ids],value),"support")
    return names,ids.astype(np.uint8)


def pairing(a,b):
    flat = np.bincount(8*a+b,minlength=64).tolist()
    return {divmod(j,8):c for j,c in enumerate(flat) if c}


def path_curve(x):
    # Directly move the k highest entries to one minimum. Works for all k from 0 to n.
    y = np.sort(x.astype(np.int64))[::-1]
    return int(y.sum())-np.r_[0,np.cumsum(y-y[-1])]


def budget_bounds(a,b):
    mean = path_curve(SCORE[b]-SCORE[a])
    weak = np.ones(len(mean),dtype=bool)
    for cut in range(7):
        z = (a<=cut).astype(np.int64)-(b<=cut)
        weak &= path_curve(z)>=0
    return mean,weak


def check_pair(engine,a,b):
    n = len(a)
    check(n==len(b)==4608,"worlds")
    counts = pairing(a,b)
    mean,weak = budget_bounds(a,b)
    joint = weak & (mean>0)
    cdf_k,mean_k,last = (int(v.sum())-1 for v in (weak,mean>0,joint))
    check(all(v<=u for u,v in zip(joint,joint[1:])) and last==limit(engine,counts),"frontier")
    for k in K:
        passed,cdf,slack,original,worst = engine.judge(encode(counts,k))
        check((passed,cdf,original-102*n,worst-102*n)==
              (joint[k],weak[k],mean[0],mean[k]),"direct shift")
    mask = 0
    for j in range(12):
        x,y = a[j::12],b[j::12]
        ok = np.all(np.sort(y)>=np.sort(x)) and SCORE[y].sum()>SCORE[x].sum()
        check(engine.judge(encode(pairing(x,y),0))[0]==ok,"per expression")
        mask+=int(ok)<<j
    return [int((b>a).sum()),int((a>b).sum()),int(mean[0]),cdf_k,mean_k,last,mask]


def counterexample(a,b,k):
    path = np.arange(len(a))
    diff = SCORE[b]-SCORE[a]
    if path_curve(diff)[k]<=0:
        criterion = "mean"
        x = diff
    else:
        for cut in range(7):
            x = (a<=cut).astype(np.int64)-(b<=cut)
            if path_curve(x)[k]<0:
                criterion = "cdf_"+str(cut)
                break
        else:
            raise ValueError("not a failure")
    sink = int(np.argmin(x))
    sources = path[np.argsort(-x,kind="stable")]
    sources = sources[x[sources]>x[sink]][:k]
    weights = np.ones(len(a),dtype=np.int64)
    weights[sources]-=1
    weights[sink]+=len(sources)
    score = int(weights@x)
    check(weights.sum()==len(a) and weights.min()>=0 and int(np.abs(weights-1).sum())<=2*k and
          (score<=0 if criterion=="mean" else score<0),"rejection")
    return dict(budget=k,criterion=criterion,weighted_numerator=score,receive=sink,
                donors=len(sources),donor_order=digest(sources.tolist()))


def summarize(rows):
    return dict(pairs=len(rows),budget=[
        [k,*[sum(r[j]>=k for r in rows) for j in (3,4,5)]] for k in K],
        per_family=[sum(bool(r[6]>>j&1) for r in rows) for j in range(12)],
        strict_all=sum(r[6]==4095 for r in rows),
        strict_any=sum(r[6]!=0 for r in rows),
        positive_but_not_dominant=sum(r[2]>0 and r[3]<0 for r in rows))


def study(root,engine):
    names,ids = payoffs(root)
    selected = [i for i,v in enumerate(names) if v.startswith("rank/7/")]
    check(len(selected)==22,"fixed selection")
    totals = dict(expressions=NAMES,order=digest(names),matrix=sha256(ids.tobytes()).hexdigest())
    for label in ("primary","s","q","m"):
        indices = selected if label=="primary" else list(range(len(names)))
        pairs = list(permutations(indices,2)) if label=="primary" else [
            (names.index("reference/"+label),i) for i in indices]
        rows = []
        failed = []
        for i,j in pairs:
            row = check_pair(engine,ids[i],ids[j])
            rows.append(row)
            if row[5]<4608:
                witness = counterexample(ids[i],ids[j],row[5]+1)
                failed.append([i,j,witness])
        proof = summarize(rows)
        proof.update(rejections=len(failed),worst_cases=digest(failed),pairs_digest=digest(pairs))
        totals[label] = proof
        yield label,dict(indices=indices,rows=rows)
    yield "summary",dict(totals,names=names)


if __name__=="__main__":
    target = Path(sys.argv[2])
    target.mkdir(mode=0o700)
    for key,data in study(Path(__file__).resolve().parent,Native(sys.argv[1])):
        payload = body(data)+b"\n"
        (target/("desk_shift_"+key+".json")).write_bytes(payload)
        print(key,len(payload),sha256(payload).hexdigest(),flush=True)
