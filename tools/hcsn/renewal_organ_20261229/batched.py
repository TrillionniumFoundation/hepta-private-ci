"""Same dense FP32 tensors as forward.py. Fuse batch and event axes for GEMM."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
from scipy.special import expit
from sklearn.datasets import load_digits
import forward
import ink
import forge


def linear(x,w,b):
    return (x.reshape(-1,x.shape[-1])@w.T+b).reshape(*x.shape[:2],w.shape[0])


def layer(x,weights,cfg):
    u=x/np.sqrt(np.mean(x*x,-1,keepdims=True)+cfg.rms_eps)
    def fc(z,site):
        return linear(z,weights[site+'.weight'],weights[site+'.bias'])
    db,g,r,da,p=forward.coefficients(fc(u,'drive'),fc(u,'time'),cfg)
    b,a=cfg.initial_boundary,cfg.initial_ready
    trace=np.empty_like(x)
    for t in range(2):
        b,a=db[:,t]*b+g[:,t]*a+r[:,t],da[:,t]*a+p[:,t]
        trace[:,t]=6*(b-.375)
    return x+cfg.effective_residual_scale*fc(trace*expit(fc(u,'gate')),'out')


def evaluate(root,size,dst):
    d=root/size
    m=json.loads((d/'manifest.json').read_text())
    cfg=forge.program.config_for(size)
    if m['source']!=forge.pin() or m['preset']!=size:
        raise ValueError('identity')
    used=set()
    def take(name):
        p=d/(name+'.npy')
        if forge.sha(p)!=m['tensors'][name]['sha256']:
            raise ValueError(name)
        used.add(name)
        return np.load(p,allow_pickle=False)
    data=load_digits()
    events=ink.features(data.images)
    cheap=ink.cheap(events)
    x=linear(events,take('input_projection.weight'),take('input_projection.bias'))
    head=take('ink.weight')
    labels=ink.bank()[1]
    projection=forward.readout(x,head,labels)
    tic=time.perf_counter()
    errors=[]
    for i in range(cfg.layers):
        w={s+'.'+t:take(f'blocks.{i}.{s}.{t}') for s in ('drive','time','gate','out')
           for t in ('weight','bias')}
        ref=forward.step_pair(x[:2],w,cfg)
        for j in range(0,len(x),256):
            x[j:j+256]=layer(x[j:j+256],w,cfg)
        errors.append(float(abs(ref-x[:2]).max()))
        if i in (0,1) or i%4==3:
            print(size,i+1,round(time.perf_counter()-tic,2),flush=True)
    if used!=set(m['tensors']) or not np.isfinite(x).all() or max(errors)>2e-6:
        raise ArithmeticError('inconsistent execution')
    full=forward.readout(x,head,labels)
    y=data.target
    pred=full.argmax(1)
    alt=cheap.argmax(1)
    receipt=dict(mode='F32 stored GEMM, merged batch and time axes',size=size,
        manifest_sha256=forge.sha(d/'manifest.json'),tensors_used=len(used),totals=m['total'],
        max_layer_deviation_two_probes=max(errors),
        scores={k:forward.score(v.argmax(1),y) for k,v in
                zip(('cheap','projection','dense'),(cheap,projection,full))},
        paired_wins=int(((pred==y)&(alt!=y)).sum()),paired_losses=int(((pred!=y)&(alt==y)).sum()),
        changed=np.flatnonzero(pred!=alt).tolist(),max_abs_delta=float(abs(full-cheap).max()))
    dst.mkdir(exist_ok=True,parents=True)
    np.savez(dst/(size+'.npz'),full=full,cheap=cheap,projection=projection)
    (dst/(size+'.json')).write_text(json.dumps(receipt,indent=1)+'\n')
    print(size,receipt['scores']['dense']['correct'],receipt['changed'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('dst',type=Path)
    p.add_argument('sizes',nargs='+',choices=forge.program.PRESETS)
    args=p.parse_args()
    for name in args.sizes:
        evaluate(args.root,name,args.dst)
