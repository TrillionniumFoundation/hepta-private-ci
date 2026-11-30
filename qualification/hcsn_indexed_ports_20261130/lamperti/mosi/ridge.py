"""Direct multimodal and unimodal ridge comparators fit only on official training videos."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import cho_factor,cho_solve


def features(d):
    tokens=d['text'];length=d['length'];mask=np.arange(tokens.shape[1])[None,:]<length[:,None]
    text=np.zeros((len(tokens),1024),dtype='f8')
    row=np.broadcast_to(np.arange(len(tokens))[:,None],tokens.shape)
    np.add.at(text,(row[mask],tokens[mask]),1.)
    text=np.log1p(text)
    def moments(x):
        x=x.astype('f8')
        mu=x.sum(1)/length[:,None]
        return np.c_[mu,np.sqrt(np.maximum(0.,(x*x).sum(1)/length[:,None]-mu*mu))]
    av=np.c_[moments(d['audio']),moments(d['face'])]
    return dict(all=np.c_[text,av],text=text,av=av)


def main(panel,out,stage):
    d=np.load(panel);idx=d['partition'];y=d['y'].astype('f8');outputs={};prediction={}
    dev=out/'ridge.dev.json'
    if stage=='test':sealed=json.loads(dev.read_bytes())
    for name,x in features(d).items():
        now=time.perf_counter();train=x[idx==0]
        mean=train.mean(0);sd=np.maximum(train.std(0),1e-6)
        xx=np.clip((x-mean)/sd,-8,8)
        # Recenter after clipping; leave intercept unpenalized.
        xx-=xx[idx==0].mean(0)
        aim=y[idx==0];offset=aim.mean();train=xx[idx==0]
        cov=train.T@train;rhs=train.T@(aim-offset)
        alphas=(1,10,100) if stage=='fit' else (sealed[name]['selected'],)
        candidates=[]
        for alpha in alphas:
            weights=cho_solve(cho_factor(cov+alpha*np.eye(len(cov)),check_finite=False),rhs,check_finite=False)
            hold=idx==(1 if stage=='fit' else 2)
            pred=xx[hold]@weights+offset;target=y[hold];non=target!=0.
            stats=dict(alpha=alpha,mae=float(np.mean(abs(pred-target))),pearson=float(np.corrcoef(target,pred)[0,1]),
                       nonneutral_accuracy=float(np.mean((pred[non]>0)==(target[non]>0))))
            candidates.append(stats)
            if stage=='test':prediction[name]=pred
        outputs[name]=dict(scores=candidates,selected=min(candidates,key=lambda q:q['mae'])['alpha'],seconds=time.perf_counter()-now)
    if stage=='fit':dev.write_text(json.dumps(outputs,indent=2)+'\n')
    else:
        (out/'ridge.test.json').write_text(json.dumps(outputs,indent=2)+'\n')
        np.savez_compressed(out/'ridge_predictions.npz',**prediction)
    print(outputs,flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('panel',type=Path);a.add_argument('out',type=Path);a.add_argument('stage',choices=['fit','test'])
    main(**vars(a.parse_args()))
