"""Frozen intent recognition benchmark, no training file, no parameter search."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import numpy as np
from .field import (SIZES,canonical,require,fetch,features,directly,physical,apply,paired,
                    decide,dig)
from .write import source,open_patch

CAT='cdd2a5c77a4079a455f8fb7e751d1ecee0e2a5a4'
TEST='799687a8367359432985b8b13d85a2baf73f92dd'
GAP=1.e-4


def acquire(folder):
    names=json.loads(fetch(folder/'categories.json',CAT))
    require(len(set(names))==77,'intent count')
    data=csv.reader(io.StringIO(fetch(folder/'test.csv',TEST).decode('utf-8-sig')))
    header=next(data)
    require(len(header)==2 and header[0].lower()=='text','column order')
    rows=list(data)
    require(all(len(row)==2 and row[1] in names for row in rows),'labels')
    text=[row[0] for row in rows]
    gold=np.array([names.index(row[1]) for row in rows])
    return names,text,gold


def plain(names,queries):
    def tokens(x):
        return set(canonical(x))
    patterns=[tokens(k) for k in names]
    return np.array([[len(p&q)/(len(p)*max(1,len(q)))**.5 for p in patterns]
                     for q in map(tokens,queries)])


def stats(y,logits):
    require(logits.shape==(len(y),77) and np.isfinite(logits).all(),'logits')
    order,margin=decide(logits)
    pred=order[:,0]
    correct=pred==y
    count=np.bincount(y,minlength=77)
    hits=np.bincount(y[correct],minlength=77)
    require(count.min()>0,'empty group')
    present=(margin>GAP)&(logits.max(axis=1)>GAP)
    return dict(n=len(y),correct=int(correct.sum()),top1=float(correct.mean()),
                macro=float((hits/count).mean()),top3=float((order[:,:3]==y[:,None]).any(axis=1).mean()),
                count=count.tolist(),hits=hits.tolist(),ties=int((margin==0).sum()),
                near=int((margin<=GAP).sum()),accepted=int(present.sum()),
                accepted_correct=int((present&correct).sum()),output=dig(pred.astype('u1')))


def difference(a,b,y):
    aa,margin=decide(a)
    bb,_=decide(b)
    left,right=aa[:,0],bb[:,0]
    return dict(disagree=int((left!=right).sum()),
                left_only=int(((left==y)&(right!=y)).sum()),
                right_only=int(((left!=y)&(right==y)).sum()),
                away=int(((left!=right)&(margin>GAP)).sum()))


def evaluate(data,drive,patch,manifest,archive):
    names,text,y=acquire(data)
    archive.mkdir(exist_ok=False,parents=True)
    x=features(text)
    d,t=directly(x)
    ref=paired(d,t)
    scores=dict(names=plain(names,text),linear=d[:,:,0],compact=ref,
                gate=d[:,:,0]/(1+np.exp(-t[:,:,0])),fixed=paired(d,np.zeros_like(t)))
    result=dict(n=len(y),count=np.bincount(y).tolist(),features=dig(x),
                no_concept=int((x[:,1:-1].sum(axis=1)==0).sum()),
                unique_features=len(np.unique(x,axis=0)),scales={})
    for size,info in manifest.items():
        c,base=source(drive,size)
        before=paired(*physical(x,c,base))
        require(all(dig(base[k][0])==info[k]['parent_tensor'] for k in ('drive','time')),'parent')
        apply(base,open_patch(patch,size,info))
        require(all(dig(base[k][0])==info[k]['post_tensor'] for k in ('drive','time')),'edit')
        a,b=physical(x,c,base)
        out=paired(a,b)
        scores['before_'+size]=before
        scores[size]=out
        np.savez(archive/(size+'.npz'),drive=a,time=b)
        result['scales'][size]=dict(drive=dig(a),time=dig(b),scores=dig(out),
            max_drive=float(np.max(abs(d-a))),max_clock=float(np.max(abs(t-b))),
            max_readout=float(np.max(abs(ref-out))),
            vs_compact=difference(ref,out,y),vs_linear=difference(out,scores['linear'],y))
    result['summary']={k:stats(y,z) for k,z in scores.items()}
    result['comparisons']={k:difference(scores['0.1B'],z,y) for k,z in scores.items()}
    # A posteriori lower bound for every deterministic decoder of this representation.
    _,group=np.unique(x,axis=0,return_inverse=True)
    matrix=np.zeros((int(group.max())+1,77),int)
    np.add.at(matrix,(group.ravel(),y),1)
    result['feature_collision_errors']=int(len(y)-matrix.max(axis=1).sum())
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('data','drive','patch','installed','archive'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(evaluate(a.data,a.drive,a.patch,json.loads(a.installed.read_bytes()),a.archive),
                     allow_nan=False,indent=2,sort_keys=True))
