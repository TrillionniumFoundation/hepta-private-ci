"""Frozen CLIP retrieval and head-only residual edits using matching upstream signals."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from sklearn.decomposition import PCA
from threadpoolctl import threadpool_limits
from retrieval import (H,SEEDS,Table,axes,generic,metrics,norm)
from scipy.special import expit

SCALES=(0.,.25,.5,1.)
METHODS=('linear_residual','native_residual','generic_residual')


def summarize(a,b,n,d,t):
    start=perf_counter()
    hold=metrics(a[n+d:n+d+t],b[n+d:n+d+t],True)
    t1=perf_counter()
    ae,be=a[n+d+t:],b[n+d+t:]
    full=metrics(ae,be,True)
    t2=perf_counter()
    fixed=[metrics(ae[i:i+220],be[i:i+220],True) for i in range(0,len(ae)//220*220,220)]
    return dict(test=hold,external=full,fixed=fixed,test_score_sort_s=t1-start,
                external_score_sort_s=t2-t1)


def fit(method,seed,im,tx,n,d,t,prices):
    # Defer target-pool projections until training and development step selection finish.
    now=perf_counter()
    px=PCA(n_components=64,svd_solver='full').fit(im[:n])
    py=PCA(n_components=64,svd_solver='full').fit(tx[:n])
    train_pairs=[];dev_pairs=[];transforms=[]
    for original,model in ((im,px),(tx,py)):
        v=model.transform(original[:n+d])
        mu=v[:n].mean(0);sd=np.maximum(v[:n].std(0),1e-6)
        transforms.append((model,mu,sd))
        scaled=(v-mu)/sd
        train_pairs.append(scaled[:n]);dev_pairs.append(scaled[n:])
    setup=perf_counter()-now;start=perf_counter()
    x,y=train_pairs
    table=None;projections=[None,None]
    if method!='linear_residual':
        aa,bb=axes(x,y)
        q,r=np.linalg.qr(np.random.default_rng(seed).normal(size=(H,H)))
        q*=np.sign(np.diag(r));projections=[aa@q,bb@q]
        table=Table(prices if method=='native_residual' else generic)
    def design(features,j):
        return features if table is None else table.f(.08+.72*expit(features@projections[j])).reshape(len(features),2*H)
    models=[];delta_dev=[]
    for j,(v,partner) in enumerate(((im,tx),(tx,im))):
        h=design(train_pairs[j],j)
        target=.5*(partner[:n]-v[:n])
        m=h.mean(0);ty=target.mean(0);hh=h-m
        w=cho_solve(cho_factor(hh.T@hh+np.eye(h.shape[1])),hh.T@(target-ty))
        offset=ty-m@w
        models.append((w,offset))
        delta_dev.append(design(dev_pairs[j],j)@w+offset)
    solve=perf_counter()-start
    start=perf_counter();dev=[]
    for scale in SCALES:
        a=norm(im[n:n+d]+scale*delta_dev[0]);b=norm(tx[n:n+d]+scale*delta_dev[1])
        dev.append(metrics(a,b))
    selected=int(np.argmax([v['r10'] for v in dev]))
    select_s=perf_counter()-start
    start=perf_counter();delta=[]
    for j,(v,v0) in enumerate(((im,px),(tx,py))):
        model,mu,sd=transforms[j];w,off=models[j]
        vv=(v0.transform(v[n+d:])-mu)/sd
        delta.append(design(vv,j)@w+off)
    infer=perf_counter()-start
    result={}
    for label,which in [('selected',selected),('full',-1)]:
        scale=SCALES[which]
        aa=im.copy();bb=tx.copy()
        aa[n+d:]=norm(aa[n+d:]+scale*delta[0]);bb[n+d:]=norm(bb[n+d:]+scale*delta[1])
        result[label]=summarize(aa,bb,n,d,t)
    return dict(method=method,seed=seed,selected_scale=SCALES[selected],dev=dev,results=result,
                pca_train_dev_s=setup,fit_s=solve,dev_select_s=select_s,
                all_held_adapter_forward_s=infer,cold_fit_after_embeddings_s=setup+solve+select_s)


def main():
    p=argparse.ArgumentParser();p.add_argument('--features',type=Path,required=True)
    p.add_argument('--price-dir',type=Path,required=True);p.add_argument('--output',type=Path,default=Path('clip_results.json'))
    args=p.parse_args();sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    receipt=json.loads((args.features/'clip_receipt.json').read_text())
    with np.load(args.features/'embeddings.npz') as f:
        raw=[f['image'],f['text']]
    assert [hashlib.sha256(v.astype('<f4').tobytes()).hexdigest() for v in raw]==receipt['embedding_digest']
    n,d,t,e=receipt['counts']
    with threadpool_limits(limits=1):
        im,tx=[norm(v.astype(float)) for v in raw]
        base=summarize(im,tx,n,d,t)
        dev=metrics(im[n:n+d],tx[n:n+d])
        runs=[fit(m,seed,im,tx,n,d,t,prices) for seed in SEEDS for m in METHODS]
    out=dict(receipt=receipt,untuned_dev=dev,frozen=base,seeds=SEEDS,scales=SCALES,runs=runs)
    args.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')
    print('Frozen and adapted CLIP retrieval finished.')


if __name__=='__main__':main()
