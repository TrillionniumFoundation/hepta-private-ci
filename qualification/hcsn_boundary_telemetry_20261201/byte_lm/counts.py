"""Smoothed corpus-only byte baselines. All context counts come from train bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time
import numpy as np
from experiment import split, exact_novel_mask, mean_bits


def records(data,n):
    x=np.frombuffer(data,dtype=np.uint8)
    length=len(x)-n+1
    out=np.zeros(length,dtype=np.uint64)
    for k in range(n):
        out=(out<<np.uint64(8))|x[k:k+length].astype(np.uint64)
    return out


def fit(data):
    uni=np.bincount(np.frombuffer(data,dtype=np.uint8),minlength=256)
    levels={}
    for k in range(1,5):
        grams,n=np.unique(records(data,k+1),return_counts=True)
        context,indices=np.unique(grams>>np.uint64(8),return_index=True)
        totals=np.add.reduceat(n,indices)
        distinct=np.diff(np.r_[indices,len(grams)])
        levels[k]=grams,n,context,totals,distinct
    return uni,levels


def score(model,data):
    uni,levels=model
    y=np.frombuffer(data,dtype=np.uint8)[1:]
    p=(uni[y]+.1)/(uni.sum()+25.6)
    losses={'unigram':-np.log(p.copy())}
    for k,(grams,nums,keys,totals,types) in levels.items():
        g=records(data,k+1); key=g>>np.uint64(8)
        def read(array,n,query):
            j=np.searchsorted(array,query)
            j=np.minimum(j,len(array)-1)
            return np.where(array[j]==query,n[j],0)
        count=read(grams,nums,g); total=read(keys,totals,key); different=read(keys,types,key)
        base=p[k-1:].copy()
        if k==1:
            losses['bigram']=-np.log((count+.1)/(total+25.6))
        # Witten–Bell interpolation, with parent used unchanged for unseen context.
        denom=total+different
        p[k-1:]=np.divide(count+different*base,denom,out=base.copy(),where=denom>0)
    assert np.all((0<p)&(p<=1))
    losses['interpolated_order4']=-np.log(p)
    return losses


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('corpus',type=Path);a.add_argument('result',type=Path);args=a.parse_args()
    train,dev,test=split(args.corpus.read_bytes())
    t=time.perf_counter()
    model=fit(train);fit_time=time.perf_counter()-t
    novel,overlap=exact_novel_mask(train,test);result={}
    for name,data in [('dev',dev),('test',test)]:
        t=time.perf_counter();logs=score(model,data)
        result[name]=dict(scoring_seconds=time.perf_counter()-t,
                          bpc={m:mean_bits(loss) for m,loss in logs.items()},
                          targets=len(data)-1)
        if name=='test':
            result[name]['novel_bpc']={m:mean_bits(loss,novel) for m,loss in logs.items()}
    result.update(train_bytes=len(train),train_fit_seconds=fit_time,overlap=overlap,
                  corpus_sha256=hashlib.sha256(args.corpus.read_bytes()).hexdigest(),
                  rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    args.result.write_text(json.dumps(result,indent=2)+'\n')
