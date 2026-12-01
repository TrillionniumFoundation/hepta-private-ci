"""Frozen-feature byte predictions and direct multiclass curvature-majorization edits."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time
import numpy as np
from scipy.optimize import brentq, minimize
from scipy.special import logsumexp, softmax
import torch
from torch.nn import functional as F
from experiment import split,SEEDS,T,sha,store
from language import ByteModel,load_fused

LAM=.01
NCLASS=256


def encoded(net,idx):
    captures=[]
    hook=net.final.register_forward_hook(lambda mod,inp,out: captures.append(out))
    try:
        with torch.no_grad():
            logits=net(torch.tensor(idx,dtype=torch.int64))
    finally:
        hook.remove()
    assert len(captures)==1
    return captures[0].numpy(),logits.numpy()


def sample_fit(net,raw):
    data=np.frombuffer(raw,dtype=np.uint8)
    tile=np.random.default_rng(771913).choice(len(data)//(T+1),256,replace=False)*(T+1)
    windows=data[tile[:,None]+np.arange(T+1)]
    hs=[];logits=[]
    for part in np.array_split(windows,4):
        h,l=encoded(net,part[:,:-1])
        hs.append(h);logits.append(l)
    hidden=np.concatenate(hs).reshape(-1,32).astype('float64')
    base=np.concatenate(logits).reshape(-1,NCLASS).astype('float64')
    mean=hidden.mean(0);center=hidden-mean
    eigen, Q=np.linalg.eigh(center.T@center/len(center))
    project=Q[:,-8:]/np.sqrt(eigen[-8:])[None,:]
    design=np.column_stack((center@project,np.ones(len(center))))
    target=windows[:,1:].reshape(-1).astype(int)
    return design,base,target,mean,project,hashlib.sha256(tile.astype('<i8').tobytes()).hexdigest()


class Objective:
    def __init__(self,x,base,y):
        self.x=x;self.base=base;self.y=y;self.row=np.arange(len(y))
        self.metric=x.T@x/(2*len(y))+LAM*np.eye(x.shape[1])
        self.shape=(x.shape[1],base.shape[1])

    def value_grad(self,w):
        logits=self.base+self.x@w
        lse=logsumexp(logits,axis=1)
        val=float((lse-logits[self.row,self.y]).mean()+.5*LAM*np.square(w).sum())
        prob=np.exp(logits-lse[:,None]);prob[self.row,self.y]-=1
        return val,self.x.T@prob/len(prob)+LAM*w

    def major(self,w):
        val,g=self.value_grad(w)
        return val,-np.linalg.solve(self.metric,g)

    def line(self,delta):
        p=self.x@delta;normsq=np.square(delta).sum()
        # All line searches start at the original zero adapter.
        def derivative(alpha):
            scaled=self.base+alpha*p
            probs=softmax(scaled,axis=1)
            return float((np.einsum('ij,ij->i',probs,p)-p[self.row,self.y]).mean()+alpha*LAM*normsq)
        upper=1.
        while derivative(upper)<0:
            upper*=2
        return brentq(derivative,0,upper,xtol=1e-9)


def fit(obj,name):
    start=time.perf_counter();cpu=time.process_time()
    w=np.zeros(obj.shape)
    trace=[]
    info={}
    if name in ('mm1','mm1-line','mm8'):
        for _ in range(8 if name=='mm8' else 1):
            val,delta=obj.major(w);trace.append(val)
            alpha=obj.line(delta) if name=='mm1-line' else 1.
            w+=alpha*delta
        info['last_scale']=alpha
    elif name=='lbfgs':
        def wrapped(z):
            val,g=obj.value_grad(z.reshape(obj.shape));trace.append(val)
            return val,g.ravel()
        opt=minimize(wrapped,w.ravel(),jac=True,method='L-BFGS-B',options=dict(maxiter=80,gtol=1e-8,ftol=1e-13,maxcor=10))
        w=opt.x.reshape(obj.shape)
        info.update(iterations=opt.nit,gradient_evaluations=opt.nfev,success=bool(opt.success),message=str(opt.message))
    elif name=='adam40':
        x=torch.from_numpy(obj.x);base=torch.from_numpy(obj.base);y=torch.from_numpy(obj.y)
        weights=torch.zeros(obj.shape,dtype=torch.float64,requires_grad=True)
        opt=torch.optim.Adam([weights],lr=.03)
        for _ in range(40):
            opt.zero_grad(set_to_none=True)
            loss=F.cross_entropy(base+x@weights,y)+.5*LAM*weights.square().sum()
            trace.append(float(loss.detach()));loss.backward();opt.step()
        w=weights.detach().numpy().copy()
    else:
        raise ValueError(name)
    finish=time.perf_counter();c1=time.process_time()
    val,g=obj.value_grad(w)
    if name.startswith('mm'):assert np.all(np.diff(trace+[val])<=1.e-11)
    return w,dict(fit_wall_seconds=finish-start,fit_cpu_seconds=c1-cpu,final_objective=val,
                  final_linf_gradient=float(np.max(abs(g))),objective_path=trace,**info)


def eval_all(net,data,mean,project,weights):
    raw=np.frombuffer(data,dtype=np.uint8);starts=np.arange(0,len(raw)-1,T//2)
    sums={k:0. for k in weights};n=0
    for q in range(0,len(starts),64):
        st=starts[q:q+64];idx=st[:,None]+np.arange(T)
        h,base=encoded(net,raw[np.minimum(idx,len(raw)-1)])
        keep=(idx<len(raw)-1)&((st[:,None]==0)|(np.arange(T)[None,:]>=T//2))
        h=h[keep].astype('float64');b=base[keep].astype('float64')
        y=raw[(idx+1)[keep]].astype(int)
        design=np.column_stack(((h-mean)@project,np.ones(len(h))))
        for k,w in weights.items():
            logits=b+design@w
            sums[k]+=float((logsumexp(logits,axis=1)-logits[np.arange(len(y)),y]).sum())
        n+=len(y)
    assert n==len(raw)-1
    return {k:v/(n*np.log(2)) for k,v in sums.items()}


def restore(study,seed):
    base_record=json.loads((study/'runs'/f'{seed}-native-phase.json').read_text())
    state=base_record['state_files']['512']
    path=study/'states'/state['filename'];assert sha(path)==state['sha256']
    net=ByteModel('native-phase').eval()
    with np.load(path,allow_pickle=False) as s:
        net.load_state_dict({k:torch.from_numpy(s[k]) for k in s.files})
    return net,state,base_record


def run(args):
    args.output.mkdir(parents=True,exist_ok=True)
    load_fused(args.lib);torch.set_num_threads(1);torch.set_num_interop_threads(1)
    train,dev,test=split(args.corpus.read_bytes())
    seal=json.loads((args.study/'validation_seal.json').read_text());assert len(seal['workers'])==15
    report=dict(protocol_sha256=sha(Path(__file__).with_name('EDIT_PROTOCOL.md')),workers=[],ridge=LAM)
    for seed in SEEDS:
        start=time.perf_counter()
        net,parent,history=restore(args.study,seed)
        x,b,y,mean,project,blocks=sample_fit(net,train)
        obj=Objective(x,b,y)
        preparation=time.perf_counter()-start
        allw={'unchanged':np.zeros(obj.shape)}
        methods=['mm1','mm1-line','mm8','adam40','lbfgs']
        order=np.random.default_rng(seed+43119).permutation(methods).tolist()
        fits={}
        for name in order:
            allw[name],fits[name]=fit(obj,name)
        filename=args.output/f'adapter-{seed}.npz'
        np.savez_compressed(filename,mean=mean,project=project,**allw)
        report['workers'].append(dict(seed=seed,parent_sha256=parent['sha256'],file=filename.name,state_sha256=sha(filename),
                                      prep_seconds=preparation,training_tokens=len(y),feature_sha256=hashlib.sha256(x.astype('<f8').tobytes()).hexdigest(),
                                      training_block_sha256=blocks,optimizer_order=order,fits=fits,
                                      parent_pretraining_seconds=next(r['fit_seconds'] for r in history['fit_records'] if r['step']==512)))
    store(args.output/'seal.json',report)
    outcomes=[]
    for row in report['workers']:
        net,_,_=restore(args.study,row['seed'])
        state_path=args.output/row['file'];assert sha(state_path)==row['state_sha256']
        with np.load(state_path,allow_pickle=False) as s:
            weights={k:s[k] for k in s.files if k not in ('mean','project')}
            dev_time=time.perf_counter();val=eval_all(net,dev,s['mean'],s['project'],weights)
            test_time=time.perf_counter();held=eval_all(net,test,s['mean'],s['project'],weights)
            end=time.perf_counter()
        fitrows=row['fits']
        parity={name:bool(f['final_objective']<=fitrows['lbfgs']['final_objective']+.0005 and
                          abs(held[name]-held['lbfgs'])<=.01 and f['fit_wall_seconds']<fitrows['lbfgs']['fit_wall_seconds'])
                for name,f in fitrows.items() if name!='lbfgs'}
        outcomes.append(dict(seed=row['seed'],dev_bpc=val,test_bpc=held,parity_vs_lbfgs=parity,
                             dev_seconds=test_time-dev_time,test_seconds=end-test_time))
        store(args.output/'results.json',dict(seal_sha256=sha(args.output/'seal.json'),outcomes=outcomes,
                                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('corpus','study','lib','output'):p.add_argument(key,type=Path)
    run(p.parse_args())
