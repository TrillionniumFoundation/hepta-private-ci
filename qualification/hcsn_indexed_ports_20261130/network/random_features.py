"""Direct ridge training of fixed random boundary cells, with the same random directions for every family."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import svd

for path in ('lamperti/mosi','lamperti/retrieval'):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/path))
try:
    from ridge import features
except ImportError:
    from mosi_ridge import features
from paired import Boundary


WIDTHS=(64,256,1024,1536)
LAMBDAS=(.1,1,10,100,1000)


def run(panel,prices,out,seed,stage):
    out.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter();d=np.load(panel);x=features(d)['all']
    part=d['partition'];y=d['y'].astype('f8')
    train=part==0;hold=part==(1 if stage=='fit' else 2)
    center=x[train].mean(0);std=x[train].std(0)
    x=np.clip((x-center)/np.maximum(std,1e-6),-8,8)
    rng=np.random.default_rng(seed);bank=rng.normal(size=(x.shape[1],1536))/np.sqrt(x.shape[1]);bias=rng.normal(0,.5,size=1536)
    z=x@bank+bias;cell=Boundary(json.loads(prices.read_bytes()))
    directions=hashlib.sha256(bank.astype('<f8').tobytes()+bias.astype('<f8').tobytes()).hexdigest()
    if stage=='test':
        seal=json.loads((out/f'{seed}.dev.json').read_bytes())
        assert directions==seal['directions_sha256']
    report={};predictions={}
    target=y[train];offset=float(target.mean());target=target-offset
    for kind in ['finance','brownian','tanh']:
        t=time.perf_counter()
        if kind=='tanh':h=np.tanh(z)
        else:
            a=1.38*np.exp(-.22*np.tanh(z))-1
            dist=cell.z(a) if kind=='finance' else a/cell.constant
            h=cell.hit(dist,1.)
        h-=h[train].mean(0)
        h/=np.maximum(h[train].std(0),1e-10)
        opts=[];inter=None
        selected=seal['families'][kind]['selected'] if stage=='test' else None
        widths=WIDTHS if stage=='fit' else sorted(set([selected['width'],1536]))
        for width in widths:
            tr=h[train,:width];ho=h[hold,:width]
            u,s,vt=svd(tr,full_matrices=False,check_finite=False,lapack_driver='gesdd')
            ut=u.T@target
            tol=np.finfo(float).eps*max(tr.shape)*s[0];good=s>tol
            if width==1536:
                weights=vt[good].T@(ut[good]/s[good])
                on_training=tr@weights+offset
                outside=ho@weights+offset
                inter=dict(rank_including_intercept=int(good.sum()+1),training_n=len(tr),
                    smallest_retained=float(s[good][-1]),condition=float(s[0]/s[good][-1]),
                    training_mean_absolute_error=float(np.mean(abs(on_training-y[train]))),
                    held_unregularized_MAE=float(np.mean(abs(outside-y[hold]))))
            if stage=='test' and width!=selected['width']:continue
            for alpha in (LAMBDAS if stage=='fit' else [selected['lambda']]):
                w=vt.T@(s*ut/(s*s+alpha));pr=ho@w+offset
                loss=float(np.mean(abs(pr-y[hold])));opts.append({'width':width,'lambda':alpha,'mae':loss})
                if stage=='test':predictions[kind]=pr
        best=min(opts,key=lambda row:row['mae'])
        report[kind]={'candidates':opts,'selected':best,'wide_interpolation':inter,'seconds':time.perf_counter()-t}
    meta=dict(seed=seed,stage=stage,directions_sha256=directions,families=report,elapsed_s=time.perf_counter()-start,
              targets=len(target),held=int(hold.sum()),all_training_rows_distinct=bool(len(np.unique(x[train],axis=0))==train.sum()))
    (out/(str(seed)+('.dev.json' if stage=='fit' else '.test.json'))).write_text(json.dumps(meta,indent=2)+'\n')
    if stage=='test':
        np.savez_compressed(out/f'{seed}.predictions.npz',**predictions,y=y[hold],videos=d['videos'][hold])
    print(stage,seed,{k:t['selected'] for k,t in report.items()},flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['panel','prices','out']:p.add_argument(name,type=Path)
    p.add_argument('seed',type=int);p.add_argument('stage',choices=['fit','test']);run(**vars(p.parse_args()))
