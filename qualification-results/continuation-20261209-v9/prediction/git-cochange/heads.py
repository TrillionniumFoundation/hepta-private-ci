"""Fit matched regularized binary readouts. The held targets are never an argument."""
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

C_VALUES = [.001, .01, .1, 1., 10.]

def sigmoid(x):
    return np.exp(-np.logaddexp(0, -x))

def sha(a):
    return hashlib.sha256(np.asarray(a, dtype='<f8').tobytes()).hexdigest()

def fit_grid(x, y, v, name, out):
    mu = x[:len(y)].mean(axis=0)
    std = x[:len(y)].std(axis=0)
    keep = std >= 1e-8
    standardized = (x[:, keep] - mu[keep]) / std[keep]
    _, s, vt = np.linalg.svd(standardized[:len(y)], full_matrices=False)
    retain = s > max(1e-12, (s[0] if s.size else 0)*1e-11)
    basis = vt[retain]
    reduced = standardized @ basis.T
    features = np.column_stack([np.ones(len(x)), reduced])
    xt = features[:len(y)]
    runs = []
    for c in C_VALUES:
        w = np.zeros(features.shape[1])
        w[0] = np.log((y.sum()+1)/(len(y)-y.sum()+1))
        reg = np.ones(len(w))/c
        reg[0] = 0.
        def objective(a):
            z=xt @ a
            return np.sum(np.logaddexp(0, z)-y*z)+.5*np.dot(reg*a,a)
        for step in range(80):
            p=sigmoid(xt @ w)
            grad=xt.T @ (p-y)+reg*w
            if np.abs(grad).max()<1e-7:break
            hess=xt.T @ ((p*(1-p))[:,None]*xt)+np.diag(reg)
            delta=np.linalg.solve(hess,grad)
            old=objective(w)
            gain=1.
            while gain>2**-16 and objective(w-gain*delta)>old-1e-4*gain*np.dot(grad,delta):
                gain*=.5
            w-=gain*delta
        prob=sigmoid(features @ w)
        error=float(np.mean((prob[len(y):len(y)+len(v)]-v)**2))
        runs.append((error,c,w,prob,step,float(np.abs(xt.T@(sigmoid(xt@w)-y)+reg*w).max())))
    error,c,w,prob,it,gradient=min(runs,key=lambda r:(r[0],r[1]))
    np.savez_compressed(out/(name+'-MODEL.npz'),mu=mu,std=std,keep=keep,basis=basis,w=w,c=np.array(c))
    info=dict(selected_c=c,validation_brier=error,rank=int(keep.sum()),svd_columns=len(basis),iterations=it,gradient_inf=gradient,
              validation_grid=[[score,reg,step,gd] for score,reg,_,_,step,gd in runs],
              original_features=x.shape[1],train_rows=len(y),validation_rows=len(v),coefficient_sha=sha(w))
    return prob,info

def main():
    root=Path.cwd()
    mode=sys.argv[1]
    ordinary=np.load(root/'ORDINARY-INPUTS.npz',allow_pickle=False)
    y=ordinary['train'].astype(np.float64);v=ordinary['validation'].astype(np.float64)
    assert len(y)==221 and len(v)==73
    out=root/('heads-'+mode);out.mkdir(mode=0o700)
    start=time.monotonic_ns();cpu=time.process_time_ns();pred={};meta={}
    if mode=='ordinary':
        pred['prior']=np.full(369,(y.sum()+1)/(len(y)+2))
        pred['crate_prior']=ordinary['crate_probability']
        data={'current':ordinary['current'],'flat_history':ordinary['history'],
              'current_and_history':np.concatenate([ordinary['current'],ordinary['history']],axis=1)}
    elif mode=='hcsn':
        data={n:np.load(root/(n+'-STATES.npy'),allow_pickle=False).reshape(369,-1) for n in ('full','reset','reversed')}
    else:raise ValueError('unknown readout set')
    for name,a in data.items():
        pred[name],meta[name]=fit_grid(a,y,v,name,out)
    frozen={}
    for name,p in pred.items():
        assert p.shape==(369,) and np.isfinite(p).all()
        frozen[name]={'validation_brier':float(np.mean((p[221:294]-v)**2)),'p':p[294:].tolist(),'all_pred_sha':sha(p)}
    selected=min(frozen,key=lambda k:(frozen[k]['validation_brier'],k))
    raw=(json.dumps(frozen,sort_keys=True,separators=(',',':'))+'\n').encode()
    (out/'FROZEN.json').write_bytes(raw)
    info=dict(mode=mode,selected_on_validation=selected,sha256=hashlib.sha256(raw).hexdigest(),models=meta,
              validation={k:r['validation_brier'] for k,r in frozen.items()},hidden_labels_read=0,wall_ns=time.monotonic_ns()-start,cpu_ns=time.process_time_ns()-cpu)
    (out/'TRAINING.json').write_text(json.dumps(info,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:q for k,q in info.items() if k!='models'},sort_keys=True))
if __name__=='__main__':main()

