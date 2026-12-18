"""Cost-sensitive first-action policies, paired outer and purged inner evaluation."""
import base64
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
REF = Path(os.environ.get('R15', HERE.parent)).resolve()/'refit'
sys.path.insert(0,str(REF))
from hybrid import d,np,X,Y,y,design,tune,gates,library

if not __debug__:
    raise RuntimeError('run with assertions')

SEEDS = [13,17,23]
ARMS = ['cold16','gate4']
COSTS = (1,2,4)
# Equal utility breaks towards the analytic threshold, then the more conservative one.
SCALES = [1,1.25,.75,1.5,.5,.25,2,0,3,4,math.inf]
TH = np.array(sorted({scale*math.log1p(c) for scale in SCALES for c in COSTS}))
INDEX = {c:np.searchsorted(TH,np.array(SCALES)*math.log1p(c)) for c in COSTS}
clock = time.process_time_ns
FIELDS = ['seed','fold','arm','train','test','inner_train','validation','split_ns',
          'fit_ns','predict_ns','fixed_ns','inner_fit_ns','inner_predict_ns','tune_ns','chosen_ns']


def digest(v):
    return hashlib.sha256(v).hexdigest()


def nested(f,tr,alias):
    s,b = (f//5+1)%4,(f%5+1)%5
    valid = tr[(d.source[tr]==s)&(d.fold[tr]==b)]
    ok = (d.source[tr]!=s)&(d.fold[tr]!=b)
    ok &= ~np.isin(d.prefix[tr],d.prefix[valid]) & ~np.isin(alias[tr],alias[valid])
    inner = tr[ok]
    assert len(valid) and len(inner)
    for attr in (d.source,d.owner,d.prefix,alias):
        assert not np.intersect1d(attr[inner],attr[valid]).size
    return inner,valid


def evaluate(arm,seed,train,test,engine):
    start = clock()
    if arm=='cold16':
        rng = np.random.default_rng(seed)
        a = rng.normal(size=(62,48))*np.sqrt(2/62)
        b = rng.normal(size=(110,27))/np.sqrt(110)/4
    else:
        a,b,_ = gates.fit(train,27,engine,2)
    x = np.column_stack((X[train],np.ones(len(train))))
    a,b = tune(x,Y[train],a,b,int(arm[4:]),True,seed)
    fit = clock()
    v = np.column_stack((X[test],np.ones(len(test))))
    z = design(v,a)@b
    top = z[:,1:].argmax(1)+1
    margin = z[np.arange(len(z)),top]-z[:,0]
    assert np.isfinite(z).all()
    # Store only the exact equivalence class under all planned decisions.
    rank = np.searchsorted(TH,margin,side='left')
    packed = np.column_stack((top,rank)).astype('u1')
    end = clock()
    assert np.array_equal(np.where(rank>0,top,0),z.argmax(1))
    return packed,fit-start,end-fit


def choose(val,target):
    top,rank = val.T
    result = []
    for c in COSTS:
        # Gain over always empty = correct nonempty - (1+c) * spurious.
        gain = (top==target).astype(int)-(1+c)*(target==0)
        choices = rank[None,:]>INDEX[c][:,None]
        result.append(int((choices@gain).argmax()))
    return result


def decisions(packed,choices):
    top,rank = packed.T
    return [np.where(rank>INDEX[c][i],top,0) for c,i in zip(COSTS,choices,strict=True)]


def denoise(arm,seed,f,tr,test,alias,engine):
    start = clock()
    inner,valid = nested(f,tr,alias)
    split = clock()-start
    val,base,scoring = evaluate(arm,seed,inner,valid,engine)
    start = clock()
    selected = choose(val,y[valid])
    tune_ns = clock()-start
    preds,fit,predict = evaluate(arm,seed,tr,test,engine)
    start = clock()
    decisions(preds,[0]*len(COSTS))
    fixed = clock()-start
    start = clock()
    decisions(preds,selected)
    chosen = clock()-start
    row = [seed,f,arm,len(tr),len(test),len(inner),len(valid),split,
           fit,predict,fixed,base,scoring,tune_ns,chosen]
    return row,val.tobytes()+preds.tobytes()


def train(out):
    out.mkdir(exist_ok=True,parents=True)
    alias = np.unique(X,axis=0,return_inverse=True)[1].ravel()
    rng = random.Random(758)
    jobs = []
    buf = bytearray()
    folds = list(d.splits(True))
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        engine = library(tmp)
        for seed in SEEDS:
            for f,blocks,test in folds:
                tr = np.concatenate(blocks)
                order = ARMS.copy()
                rng.shuffle(order)
                for arm in order:
                    row,raw = denoise(arm,seed,f,tr,test,alias,engine)
                    jobs.append(row)
                    buf.extend(raw)
            print('paired outer and inner:',seed,flush=True)
    (out/'scores.z.b64').write_bytes(base64.b64encode(zlib.compress(buf,9))+b'\n')
    with (out/'cpu.csv').open('w') as fd:
        w = csv.writer(fd,lineterminator='\n')
        w.writerow(FIELDS)
        w.writerows(jobs)


if __name__=='__main__':
    train(Path(sys.argv[1]))
