"""Can equally many prediction trees approximate the two-head hindsight gain?"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np

from meter_source import HERE,check
from quarter_bare import mapped
from weekly_calendar import FIRST,sample
from weekly_enrich import more
from weekly_frozen import load,traverse
from weekly_rank import R,D,corpus,priority
from weekly_swap import LOCK,select
from weekly_train import path
from weekly_worker import book


def raw_scores(folder,root):
    outputs = {k:[] for k in (R,D)}
    tables = book()
    for g,model in enumerate(tables):
        columns = sample(folder,g,"C")
        features = []
        for col,p,_ in model["prices_and_cuts"]:
            # Reconstruct the same marginal input for each row, then vectorize.
            previous = None
            for i in range(0,140,28):
                x = [x for _,x,_ in columns[col][i:i+28]]
                features.append(more(x,previous,p,FIRST.weekday()))
                previous = x
        v = np.vstack(features)
        for name in (R,D):
            forest = load(path(root,g,name),model["files"][name]["sha256"],35)
            result = np.stack([traverse(t,v) for t in forest])
            outputs[name].append(result.reshape(48,37,5,28))
        outputs.setdefault("_level",[]).append(v[:,0].reshape(37,5,28))
    level = np.stack(outputs.pop("_level")).transpose(2,0,1,3).reshape(-1,28)
    def layout(key):
        return np.stack(outputs[key]).transpose(1,3,0,2,4).reshape(48,-1,28).copy()
    return layout(R),layout(D),level


def ordinal(values,b,level=None):
    estimate = values.reshape(len(values),-1).mean(axis=0).reshape(-1,28)
    if level is not None:
        estimate *= 1+level
        estimate /= 1+estimate
    return priority(np.rint(1e6*estimate).astype(np.int64),b)


def masks():
    # Three placements of the same 16:32 split. All 48 tree seeds used once.
    for i in range(3):
        yield f"third_{i}",np.arange(48)%3==i
    for count in (8,12,16,20,24,28,32,36,40):
        yield f"prefix_{count}",np.arange(48)<count


def test(folder,root,work,native):
    p,delta,base,r,d = corpus(folder,work)
    a,b,level = raw_scores(folder,root)
    check(np.array_equal(ordinal(a,base,level),r),"relative")
    check(np.array_equal(ordinal(b,base),d),"direct")
    proof = json.loads((HERE/"weekly_verify.json").read_bytes())
    reports = {}
    handles = []
    count = 0
    try:
        fn = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        for key,mask in masks():
            scores = 7*ordinal(a[mask],base,level)+16*ordinal(b[~mask],base)
            choices = [select(fn,row.tolist(),[0]*28,v.tolist())[0]
                       for row,v in zip(scores,base,strict=True)]
            bits = np.array(choices)
            count += bits.size
            require = priority(scores,base)>=28-base.sum(axis=1,keepdims=True)
            check(np.array_equal(bits,require),"order")
            cost = np.where(bits,p,delta).sum(axis=1)
            loss = 1000000*cost//(28*p[:,0]+delta.sum(axis=1))
            grouped = loss.reshape(5,10,37).sum(axis=(0,2))
            saved = [proof["groups"][i][D]["loss"]-int(v) for i,v in enumerate(grouped)]
            reports[key] = dict(relative=int(mask.sum()),direct=int((~mask).sum()),
                                predictions=48*len(bits)*28,reads=int(bits.sum()),
                                loss=int(loss.sum()),hits=int((bits==(delta>p)).sum()),
                                wins_direct=sum(x>0 for x in saved),savings=saved,
                                sha256=sha256(bits.astype("u1").tobytes()).hexdigest())
    finally:
        while handles:
            os.close(handles.pop())
    return dict(methods=reports,rank_calls=count,reference=proof["total"][D])


if __name__=="__main__":
    print(json.dumps(test(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
