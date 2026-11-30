"""Evaluate frozen boundary-positive, regenerative encoders on original time-series splits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve_triangular
from scipy.spatial.distance import cdist
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits

from stack import encode


def read_ts(path):
    in_data=False;rows=[];labels=[];dims=None
    for raw in path.read_text(encoding="utf8").splitlines():
        line=raw.strip()
        if not line or line.startswith("#"):continue
        if not in_data:
            if line.lower()=="@data":in_data=True
            continue
        fields=line.split(":"); vals=[np.fromstring(a,sep=",") for a in fields[:-1]]
        if not vals or not all(len(v)>0 and np.isfinite(v).all() for v in vals):raise ValueError(str(path))
        if dims is None:dims=len(vals)
        if not all(len(v)==len(vals[0]) for v in vals) or len(vals)!=dims:raise ValueError("unaligned dimensions")
        t=np.linspace(0.,1,len(vals[0]));u=np.linspace(0.,1,20)
        rows.append(np.column_stack([np.interp(u,t,v) for v in vals]));labels.append(fields[-1].strip())
    return np.stack(rows),labels


def train(x,y,test,truth,calibrate):
    n=len(x);cls=int(y.max()+1);hot=np.eye(cls)[y];ym=hot.mean(axis=0)
    mu=x.mean(axis=0);z=x-mu
    cf=cho_factor(z.T@z+np.eye(z.shape[1]),lower=True)
    w=cho_solve(cf,z.T@(hot-ym));b=ym-mu@w
    u=solve_triangular(cf[0],z.T,lower=True)
    h=1/n+np.einsum("ji,ji->i",u,u)
    scores=x@w+b;loo=hot+(scores-hot)/(1-h[:,None]);scale=calibrate(loo,y)
    # Positive-temperature calibration preserves top-one predictions.
    logits=scale*(test@w+b);pred=logits.argmax(axis=1)
    return dict(correct=int((pred==truth).sum()),total=len(truth),
        ce=float((logsumexp(logits,axis=1)-logits[np.arange(len(truth)),truth]).mean()),
        balanced_accuracy=float(np.mean([(pred[truth==i]==i).mean() for i in range(cls)])),
        inverse_temperature=scale,prediction_sha256=sha256(pred.astype('<i2').tobytes()).hexdigest()),w,b,pred


def main():
    ap=argparse.ArgumentParser();ap.add_argument("data",type=Path);ap.add_argument("convex",type=Path)
    ap.add_argument("dual",type=Path);ap.add_argument("pricing",type=Path);ap.add_argument("put",type=Path)
    ap.add_argument("dataset");ap.add_argument("--out",type=Path,default=Path("results"));a=ap.parse_args()
    for p in (a.convex,a.dual):sys.path.insert(0,str(p.resolve()))
    from compare import calibration
    from dual import load,Equity
    if sha256(a.pricing.read_bytes()).hexdigest()!="fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35":raise ValueError("original pricing hash")
    if sha256(a.put.read_bytes()).hexdigest()!="f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac":raise ValueError("put hash")
    curve=Equity(load(a.pricing),load(a.put).common_wall_put)
    paths=[a.data/(a.dataset+"_"+part+".ts") for part in ("TRAIN","TEST")]
    (x0,yl),(xt0,tl)=[read_ts(p) for p in paths]
    classes=sorted(set(yl));labels={v:i for i,v in enumerate(classes)}
    y=np.array([labels[q] for q in yl]);truth=np.array([labels[q] for q in tl])
    mu=x0.mean(axis=(0,1));sd=np.maximum(x0.std(axis=(0,1)),1e-8)
    x=(x0-mu)/sd;test=(xt0-mu)/sd
    nearest=y[cdist(test.reshape(len(test),-1),x.reshape(len(x),-1)).argmin(axis=1)]
    weights={'mean':mu,'sd':sd,'nearest_prediction':nearest, 'truth':truth}
    rows={}
    a.out.mkdir(parents=True,exist_ok=True)
    with threadpool_limits(limits=1):
        for kind in ["raw","lif","single_price","price_two","no_feedback","poly_two","wall_only","no_reset"]:
            start=perf_counter();hx,train_check=encode(x,kind,curve);encode_s=perf_counter()-start
            ht,test_check=encode(test,kind,curve)
            start=perf_counter();r,w,b,pred=train(hx,y,ht,truth,calibration);fit_s=perf_counter()-start
            rows[kind]=dict(**r,train_encode_s=encode_s,fit_s=fit_s,
                            train_state=train_check,held_state=test_check,features=hx.shape[1])
            weights[kind+'_w']=w;weights[kind+'_b']=b
            weights[kind+'_scale']=r['inverse_temperature'];weights[kind+'_pred']=pred
    path=a.out/(a.dataset+'.npz');np.savez_compressed(path,**weights)
    stats=dict(dataset=a.dataset,train=len(x),test=len(test),dims=x.shape[-1],classes=classes,
               source_files={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
               nearest_correct=int((nearest==truth).sum()),encoders=rows,
               weights_sha256=sha256(path.read_bytes()).hexdigest(),
               stack_sha256=sha256(Path(__file__).with_name('stack.py').read_bytes()).hexdigest())
    (a.out/(a.dataset+'.json')).write_text(json.dumps(stats,indent=2)+"\n")
    print(a.dataset,{k:v["correct"] for k,v in rows.items()},flush=True)


if __name__=="__main__":main()
