"""Label-only inverse actuator writes and ordinary backprop on held sports participants."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
from zipfile import ZipFile
import numpy as np
from scipy.linalg import solve
from scipy.sparse.linalg import cg
from scipy.special import expit,softmax

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from har import PriceTable,moments
from reversible import Wire
from depth import block

SHA='f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e'
digest=lambda b:hashlib.sha256(b).hexdigest()


def prepare(src,out):
    t=perf_counter()
    assert digest(src.read_bytes())==SHA
    feats=[];subjects=[];labels=[];segments=[]
    with ZipFile(src) as z:
        for c in range(19):
            for s in range(1,9):
                for seg in range(1,61,5):
                    name=f'data/a{c+1:02}/p{s}/s{seg:02}.txt'
                    a=np.loadtxt(io.BytesIO(z.read(name)),delimiter=',',usecols=[0,1,2,9,10,11,27,28,29])
                    assert a.shape==(125,9)
                    a=np.stack([a[:62].T,a[-62:].T],axis=1)
                    v=np.stack([a.mean(-1),a.std(-1),np.abs(np.diff(a,axis=-1)).mean(-1),
                                a[...,-15:].mean(-1)-a[...,:15].mean(-1)],axis=-1)
                    feats.append(v.reshape(-1));subjects.append(s);labels.append(c);segments.append(seg)
    np.savez_compressed(out/'panels.npz',X=feats,subject=subjects,y=labels,segment=segments)
    info=dict(input_archive_sha256=SHA,panels_sha256=digest((out/'panels.npz').read_bytes()),
              source='https://archive.ics.uci.edu/dataset/256/daily+and+sports+activities',
              data_preparation_seconds=perf_counter()-t,rows=len(labels),classes=19,subjects=8,
              platform=platform.platform(),model=next((k.split(':',1)[1].strip() for k in Path('/proc/cpuinfo').read_text().splitlines() if k.startswith('model name')),None))
    (out/'preparation.json').write_text(json.dumps(info,indent=2)+'\n')


def ridge(a,target,iterative=False):
    gram=a.T@a+np.diag(np.r_[np.ones(72),0])
    rhs=a.T@target
    if not iterative:
        return solve(gram,rhs,assume_a='pos')
    cols=[]
    for r in rhs.T:
        v,flag=cg(gram,r,rtol=1e-11,atol=0,maxiter=500)
        assert flag==0
        cols.append(v)
    return np.stack(cols,axis=1)


def codes(x,y,name):
    if name=='prototype':
        return np.tanh(np.stack([x[y==i].mean(0) for i in range(19)]))
    rng=np.random.default_rng(int(name))
    return np.stack([rng.permutation(np.repeat([-1.,1.],36)) for _ in range(19)])


def packet(wire,h,jac=False):
    s=expit(h.reshape(-1,18,4))
    x=.04+.72*s
    if not jac:
        return wire.forward(x)[0].reshape(-1,72)
    result,J=block(wire,x,True)
    # block's output already includes .72; logit-to-distance chain has the same factor.
    return ((result-.04)/.72).reshape(-1,72),J*(s*(1-s))[...,None,:]


def distances(values,book,sd):
    z=values/sd;c=book/sd
    return (np.sum(z**2,1)[:,None]+np.sum(c**2,1)[None,:]-2*z@c.T)/72


def objective(w,a,y,book,sd,wire,mode):
    p,J=packet(wire,a@w,True);n=len(y);dim=72
    if mode=='mse':
        error=(p-book[y])/sd
        loss=np.mean(error**2)
        dp=2*error/(sd*dim*n)
    else:
        logits=-distances(p,book,sd)/.3
        post=softmax(logits,axis=1)
        loss=-np.log(np.maximum(post[np.arange(n),y],1e-200)).mean()
        post[np.arange(n),y]-=1
        dp=2*(post@book)/(.3*dim*n*sd**2)
    da=np.einsum('ngj,ngji->ngi',dp.reshape(n,18,4),J).reshape(n,72)
    return float(loss),a.T@da


def optimize(a,y,book,sd,wire,w,stream,mode):
    w=w.copy();m=np.zeros_like(w);v=np.zeros_like(w)
    for k,ix in enumerate(stream,1):
        loss,g=objective(w,a[ix],y[ix],book,sd,wire,mode)
        g[:-1]+=w[:-1]/(len(y)*72)
        m=.9*m+.1*g;v=.999*v+.001*g**2
        w-=.012*(m/(1-.9**k))/(np.sqrt(v/(1-.999**k))+1e-8)
    return w


def run(fold,src,price,out):
    t=perf_counter();d=np.load(src)
    all_x=d['X'];labels=d['y'];subjects=d['subject']
    test=np.isin(subjects,[2*fold+1,2*fold+2]);train=~test
    mu,sd=moments(all_x[train]);x=np.clip((all_x-mu)/sd,-6,6)
    a=np.c_[x,np.ones(len(x))]
    atr,ate=a[train],a[test];y,ye=labels[train],labels[test]
    assert (len(y),len(ye))==(1368,456)
    wire=Wire(PriceTable(price.read_bytes()),True)
    norm_sec=perf_counter()-t
    rng=np.random.default_rng(81306+fold);stream=rng.integers(0,len(y),(240,96))
    stream_sha=digest(stream.tobytes())
    rows={};weights={};preds={'subjects':subjects[test],'labels':ye,'segments':d['segment'][test]}
    weights.update(input_mean=mu,input_std=sd)
    t=perf_counter();raw=ridge(atr,np.eye(19)[y]);raw_sec=perf_counter()-t
    t=perf_counter();preds['raw']=(ate@raw).argmax(1);raw_infer=perf_counter()-t
    weights['raw']=raw
    checks={}
    for name in ('13','29','61','prototype'):
        t=perf_counter();proto=codes(x[train],y,name);book=packet(wire,proto);psd=np.maximum(book.std(0),.02)
        code_sec=perf_counter()-t
        t=perf_counter();q,its=wire.inverse(book.reshape(-1,18,4));recovered=np.log((q-.04)/(.76-q)).reshape(-1,72)
        inv_sec=perf_counter()-t
        maxerr=float(np.max(abs(recovered-proto)))
        assert maxerr<1e-10
        t=perf_counter();direct=ridge(atr,recovered[y]);dir_sec=perf_counter()-t
        t=perf_counter();iterative=ridge(atr,recovered[y],True);iter_sec=perf_counter()-t
        maxscore=float(np.max(abs(ate@(iterative-direct))))
        assert maxscore<1e-6
        weights[name+'_code_logits']=proto
        def assess(arm,w,fitsec,linear=False):
            t=perf_counter()
            h=ate@w
            if linear:
                decisions=distances(h,proto,np.maximum(proto.std(0),.02)).argmin(1)
            else:
                decisions=distances(packet(wire,h),book,psd).argmin(1)
            infer=perf_counter()-t;key=name+'_'+arm
            preds[key]=decisions
            weights[key]=w
            rows[key]=dict(accuracy=float(np.mean(decisions==ye)),fit_seconds=float(fitsec),inference_seconds=infer)
        assess('inverse',direct,dir_sec)
        assess('linear',direct,dir_sec,True)
        assess('iterative',iterative,iter_sec)
        assert np.array_equal(preds[name+'_inverse'],preds[name+'_iterative'])
        zero=np.zeros_like(direct)
        # Derivative check at nonzero weights, so nearest-code CE is differentiated at interior points.
        checks[name]={'inverse_max_logit_error':maxerr,'cg_test_logit_error':maxscore,
                      'inverse_seconds':inv_sec,'code_construction_seconds':code_sec,'inverse_iterations':its}
        if name=='13':
            probe=rng.normal(scale=.02,size=zero.shape);direction=rng.normal(size=zero.shape);direction/=np.linalg.norm(direction)
            for mode in ('mse','ce'):
                l,g=objective(probe,atr[:11],y[:11],book,psd,wire,mode)
                eps=1e-5
                fd=(objective(probe+eps*direction,atr[:11],y[:11],book,psd,wire,mode)[0]-objective(probe-eps*direction,atr[:11],y[:11],book,psd,wire,mode)[0])/(2*eps)
                err=float(abs(fd-np.sum(g*direction)))
                assert err<5e-6
                checks[name][mode+'_directional_error']=err
        for arm,start,mode in [('bp_mse',zero,'mse'),('bp_ce',zero,'ce'),('warm_ce',direct,'ce')]:
            t=perf_counter();w=optimize(atr,y,book,psd,wire,start,stream,mode);sec=perf_counter()-t
            assess(arm,w,sec)
        print(fold,name,'complete',flush=True)
    np.savez_compressed(out/f'predictions_{fold}.npz',**preds)
    np.savez_compressed(out/f'weights_{fold}.npz',**weights)
    result=dict(fold=fold,held_subjects=[2*fold+1,2*fold+2],raw_accuracy=np.mean(preds['raw']==ye),
                raw_fit_seconds=raw_sec,raw_inference_seconds=raw_infer,
                preprocess_seconds=norm_sec,train_stream_sha256=stream_sha,checks=checks,arms=rows,
                weight_sha256=digest((out/f'weights_{fold}.npz').read_bytes()),
                predictions_sha256=digest((out/f'predictions_{fold}.npz').read_bytes()))
    (out/f'fold_{fold}.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('prepare','run'));p.add_argument('source',type=Path)
    p.add_argument('output',type=Path);p.add_argument('--price',type=Path);p.add_argument('--fold',type=int)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    if a.action=='prepare':
        prepare(a.source,a.output)
    else:
        run(a.fold,a.source,a.price,a.output)


if __name__=='__main__':
    main()
