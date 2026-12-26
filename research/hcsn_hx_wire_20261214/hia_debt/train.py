"""A-contract native Q27 training and matched FP64 comparison."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter,thread_time

import numpy as np
from scipy.special import softmax

import experiment
import flow
from debt_put.solution import pair
from native_hia2.adapter import Engine, fixed, flat, unflat, NAMES
from native_hia2.benchmark import digest, delta,report
from .model import Q,ROOT,H,RATIO,assembly,exact,reference_kernel,shifted,workload

BUILD=json.loads((ROOT/'build.json').read_text())
IMAGES=BUILD['images']


class DebtEngine(Engine):
    def __init__(self,folder):
        super().__init__(folder/'cell.so',IMAGES['cell']['artifact_sha256'])

    def check(self):
        code=assembly(json.loads((ROOT/'fit.json').read_text()))
        cases=workload(code)['cases']
        assert set(c['function'] for c in cases)==set(IMAGES['cell']['exports'])
        for c in cases:
            f=getattr(self.lib,c['function'])
            f.argtypes=[ct.c_int64]*len(c['arguments'])
            f.restype=ct.c_int64
            if f(*c['arguments'])!=c['expected']['values'][0]:
                raise AssertionError(c['function'])


def grid(engine):
    x=np.unique(np.r_[np.linspace(-2,1.6,131073),np.arange(-32,33)/Q,.32])
    q=engine.grid(x)[:,:4]
    ref=np.asarray(exact(x)).T
    two_hit=pair(H,RATIO,x,panic=True)[1]
    return dict(n=x.size,sha256=digest(q),contact=q[x==0].ravel().tolist(),
                maxima=np.max(abs(q/Q-ref),axis=0).tolist(),
                loss_errors_vs_double_hit=float(abs(q[:,1]/Q-two_hit).max()),
                price_error=float(np.max(np.abs((q[:,1]/Q-ref[:,1])*(H.D-H.Q)))),
                wrong_slope_signs=int(np.sum((q[:,2]<0)|(q[:,3]>0))))


def compare(engine,p,part):
    x,y,_=part
    x,y=fixed(x[:48]),np.ascontiguousarray(y[:48],dtype=np.int64)
    par=unflat(p/Q,x.shape[-1])
    z,m,g,di=engine.batch(p,x,y,True)
    def run(weights,dy=None):
        return flow.run('hx',weights,x/Q,dy,kernel=shifted,input_grad=True)
    z0,_,_,stats=run(par)
    dy=softmax(z0,axis=1)
    dy[np.arange(len(y)),y]-=1
    _,_,grads,ref=run(par,dy/len(y))
    direction=np.random.default_rng(855).normal(size=p.size)
    direction/=np.linalg.norm(direction)
    def f(h):
        return experiment.ce(run(unflat(p/Q+h*direction,x.shape[-1]))[0],y)
    fd=(f(1e-5)-f(-1e-5))/2e-5
    return dict(hash=digest(z,m,g,di),wire=delta(m/Q,stats['wire']),logits=delta(z/Q,z0),
                gradients=delta(g/Q,flat(grads)),inputs=delta(di/Q,ref['dX']),
                fd_error=abs(fd-float(direction@(g/Q))),fp64_fd_error=abs(fd-float(direction@flat(grads))))


def fit_one(task,seed,data,engine,kernel):
    (x,y,_),(v,yv,_),(t,yt,_)=data
    native=engine is not None
    rng=np.random.default_rng(1000+seed)
    initial=flow.init('hx',x.shape[-1],16,10,np.random.default_rng(seed))
    best=np.inf
    chosen=30
    selected=None
    path=sha256()
    trace=[]
    steps=0
    start,clock=perf_counter(),thread_time()
    if native:
        p=fixed(flat(initial))
        velocity=np.zeros_like(p)
        x,v,t=map(fixed,(x,v,t))
        y=np.ascontiguousarray(y,dtype=np.int64)
        def infer(a,b):
            return engine.batch(a,b)[0]/Q
    else:
        p=initial
        velocity={k:np.zeros_like(a) for k,a in p.items()}
        def infer(a,b):
            return flow.run('hx',a,b,kernel=kernel)[0]
    for epoch in range(1,31):
        loss=0.
        order=rng.permutation(len(y))
        for i in range(0,len(y),48):
            sel=order[i:i+48]
            u,target=x[sel],y[sel]
            if native:
                z,_,grad,_=engine.batch(p,u,target)
                z=z/Q
                engine.step(p,velocity,grad)
                path.update(bytes.fromhex(digest(p,velocity,grad)))
            else:
                z=infer(p,u)
                dy=softmax(z,axis=1)
                dy[np.arange(len(sel)),target]-=1
                grad=flow.run('hx',p,u,dy/len(sel),kernel=kernel)[2]
                for k in NAMES:
                    velocity[k]=.9*velocity[k]+grad[k]
                    p[k]-=.05*velocity[k]
            steps+=1
            loss+=len(sel)*experiment.ce(z,target)
        trace.append(loss/len(y))
        if task=='digits':
            score=experiment.ce(infer(p,v),yv)
            if score<best:
                best,chosen=score,epoch
                selected=p.copy() if native else {k:a.copy() for k,a in p.items()}
    if selected is None:
        selected=p
    zdev,ztest=infer(selected,v),infer(selected,t)
    row=dict(wall=perf_counter()-start,cpu=thread_time()-clock,chosen=chosen,steps=steps,
             dev=report(zdev,yv),test=report(ztest,yt),train_curve=trace,
             predictions_sha256=sha256(ztest.argmax(1).astype('u1').tobytes()).hexdigest())
    if native:
        row.update(steps_sha256=path.hexdigest(),weights_sha256=digest(selected,p,velocity),
                   gradients=[compare(engine,q,data[0]) for q in (fixed(flat(initial)),selected,p)])
    return row,ztest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('images',type=Path)
    parser.add_argument('--audio',default='../audio')
    parser.add_argument('--output',type=Path,required=True)
    opt=parser.parse_args()
    start=perf_counter()
    engine=DebtEngine(opt.images)
    result=dict(cell_sha256=IMAGES['cell']['artifact_sha256'],setup_seconds=perf_counter()-start,
                grid=grid(engine),runs=[])
    print(result['grid'],flush=True)
    kernel=reference_kernel()
    for task in ('digits','audio'):
        data=experiment.load_data(task,opt.audio)
        for j,seed in enumerate(experiment.SEEDS):
            order=['hia','fp64'] if j%2==0 else ['fp64','hia']
            row=dict(task=task,seed=seed,order=order)
            outputs={}
            for key in order:
                row[key],outputs[key]=fit_one(task,seed,data,engine if key=='hia' else None,kernel)
            h,f=outputs['hia'],outputs['fp64']
            row.update(changed=int(np.sum(h.argmax(1)!=f.argmax(1))),logit_delta=delta(h,f))
            print(task,seed,row['hia']['test']['accuracy'],row['fp64']['test']['accuracy'],
                  row['changed'],flush=True)
            result['runs'].append(row)
    opt.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
