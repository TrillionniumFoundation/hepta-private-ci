"""Reproduce the HIA versus C++ Q27 and separate FP64 training experiment."""
import argparse
import json
import platform
from hashlib import sha256
from time import perf_counter, thread_time

import numpy as np
from scipy.special import softmax
import flow
import experiment
from .adapter import Engine, NAMES, ROOT, Q, fixed, flat, unflat

HASH = 'efab47b1aeb1a6baaf6b40774a80b92ff966e6e31a1561e52cfaa55ba37a6108'


def digest(*arrays):
    m = sha256()
    for a in arrays:
        m.update(np.asarray(a).astype('<i8',copy=False).tobytes())
    return m.hexdigest()


def delta(got, ref):
    diff = got-ref
    return {'max':float(np.abs(diff).max()), 'norm_rel':float(np.linalg.norm(diff)/np.linalg.norm(ref))}


def compare_gradient(engine, p, data):
    x,y,_ = data
    xx, yy = fixed(x[:48]), np.ascontiguousarray(y[:48],dtype=np.int64)
    par = unflat(p/Q,x.shape[-1])
    z,m,g,di = engine.batch(p,xx,yy,input_grad=True)
    z0,_,_,stats = flow.run('hx',par,xx/Q,kernel=flow.exact)
    dy = softmax(z0,axis=1)
    dy[np.arange(len(yy)), yy] -= 1
    _,_,gs,other = flow.run('hx',par,xx/Q,dy/len(yy),kernel=flow.exact,input_grad=True)
    # Independent central difference of the real objective along a joint
    # parameter direction; the integer staircase itself has no such derivative.
    direction = np.random.default_rng(730).normal(size=p.size)
    direction /= np.linalg.norm(direction)
    def obj(a):
        v = flow.run('hx',unflat(p/Q+a*direction,x.shape[-1]),xx/Q,kernel=flow.exact)[0]
        return experiment.ce(v,yy)
    fd = (obj(1e-5)-obj(-1e-5))/2e-5
    return dict(hash=digest(z,m,g,di), logits=delta(z/Q,z0), wire=delta(m/Q,stats['wire']),
                params=delta(g/Q,flat(gs)), inputs=delta(di/Q,other['dX']),
                float_fd_error=abs(fd-float(direction@flat(gs))),
                q27_fd_error=abs(fd-float(direction@(g/Q))))


def grids(engine):
    x = np.unique(np.r_[np.linspace(-2,1.6,131073), np.arange(-32,33)/Q, .32])
    y = engine.grid(x)
    xv = np.linspace(-20.,20.,131073)
    yv = engine.grid(xv)
    v = np.array(flow.exact(x)).T
    signs = y[:,1].astype(float)/Q
    return dict(n=len(x), n_drive=len(xv), digest=digest(y,yv),
                call_panic_dc_dp=np.max(abs(y[:,:4]/Q-v),axis=0).tolist(),
                panic_range=[float(signs.min()),float(signs.max())],
                negative_call_count=int((y[:,0]<0).sum()),
                positive_panic_slope=int((y[:,3]>0).sum()),
                contact=y[x==0,:4].ravel().tolist(),
                tanh=float(abs(yv[:,4]/Q-np.tanh(xv)).max()),
                negexp=float(abs(yv[:,5]/Q-np.exp(np.minimum(xv,0))).max()))


def report(z,y):
    return dict(n=len(y),correct=int((z.argmax(1)==y).sum()),
                accuracy=float((z.argmax(1)==y).mean()),ce=experiment.ce(z,y))


def train(name, data, seed, engine, epochs):
    (xx,y,_),(dev,yd,_),(test,yt,_) = data
    d=xx.shape[-1]
    rng=np.random.default_rng(1000+seed)
    initial=flow.init('hx',d,16,10,np.random.default_rng(seed))
    baseline=engine is None
    start=perf_counter(),thread_time()
    if baseline:
        p=initial
        vel={k:np.zeros_like(a) for k,a in p.items()}
        train=xx
        def forward(a,x):
            return flow.run('hx',a,x)[0]
    else:
        p=fixed(flat(initial))
        vel=np.zeros_like(p)
        train,dev,test=map(fixed,(xx,dev,test))
        y=np.ascontiguousarray(y,dtype=np.int64)
        def forward(a,x):
            return engine.batch(a,x)[0]/Q
    selected=None
    best=np.inf
    chosen=epochs
    trace=[]
    trajectory=sha256()
    for epoch in range(1,epochs+1):
        idx=rng.permutation(len(y))
        loss=0.
        for i in range(0,len(idx),48):
            ix=idx[i:i+48]
            if baseline:
                z=forward(p,train[ix])
                dy=softmax(z,axis=1)
                dy[np.arange(len(ix)),y[ix]]-=1
                grad=flow.run('hx',p,train[ix],dy/len(ix))[2]
                for key in NAMES:
                    vel[key]=.9*vel[key]+grad[key]
                    p[key]-=.05*vel[key]
            else:
                z,_,grad,_=engine.batch(p,train[ix],y[ix])
                z=z/Q
                engine.step(p,vel,grad)
                trajectory.update(bytes.fromhex(digest(p,vel,grad)))
            loss+=experiment.ce(z,y[ix])*len(ix)
        trace.append(loss/len(y))
        if name=='digits':
            score=experiment.ce(forward(p,dev),yd)
            if score<best:
                best,chosen=score,epoch
                selected={k:v.copy() for k,v in p.items()} if baseline else p.copy()
    if selected is None:
        selected=p
    dev_z=forward(selected,dev)
    test_z=forward(selected,test)
    elapsed=perf_counter()-start[0],thread_time()-start[1]
    row=dict(dataset=name, seed=seed, epochs=epochs, chosen=chosen, seconds=elapsed[0],
             cpu_seconds=elapsed[1], train_curve=trace, dev=report(dev_z,yd), test=report(test_z,yt))
    if not baseline:
        row.update(steps_sha256=trajectory.hexdigest(), outputs_sha256=digest(
            selected,p,vel,fixed(dev_z),fixed(test_z)))
        row['gradients']=[compare_gradient(engine,q,data[0])
                          for q in (fixed(flat(initial)),selected,p)]
    return row


def compare_result(a,b):
    def no_timing(x):
        return {k:v for k,v in x.items() if k not in ('seconds','cpu_seconds')}
    if a['grid']!=b['grid'] or [no_timing(x) for x in a['runs']] != [no_timing(x) for x in b['runs']]:
        raise ValueError('fixed-point backends disagree')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--hia',type=str,help='use the original independently re-hashed shared image')
    parser.add_argument('--fp64',action='store_true')
    parser.add_argument('--audio',default='../audio')
    parser.add_argument('--epochs',type=int,default=30)
    parser.add_argument('--seeds',nargs='+',type=int,default=list(experiment.SEEDS))
    parser.add_argument('--output',required=True)
    parser.add_argument('--check-control')
    cfg=parser.parse_args()
    if cfg.fp64 and cfg.hia:
        raise ValueError('choose one backend')
    start=perf_counter()
    engine=None if cfg.fp64 else Engine(cfg.hia,HASH)
    init=perf_counter()-start
    output=dict(backend='flow_fp64' if cfg.fp64 else engine.backend, setup_seconds=init,
                machine=platform.machine(), os=platform.system(),
                grid=None if cfg.fp64 else grids(engine), runs=[])
    if cfg.hia:
        output.update(native_sha256=HASH)
    for name in ('digits','audio'):
        data=experiment.load_data(name,cfg.audio)
        for seed in cfg.seeds:
            row=train(name,data,seed,engine,cfg.epochs)
            output['runs'].append(row)
            print(name,seed,round(row['seconds'],3),row['test']['accuracy'],flush=True)
    if cfg.check_control:
        with open(cfg.check_control) as fp:
            compare_result(output,json.load(fp))
        output['matched_control']=True
    with open(cfg.output,'w') as fp:
        json.dump(output,fp,allow_nan=False,ensure_ascii=False,indent=2)
        fp.write('\n')


if __name__ == '__main__':
    main()
