"""End-to-end same-quality timing for a trained prescribed-regime cell and softmax."""
import ctypes as ct
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'shared'))
from batch import Shared, INT, REAL
from model import Observer, initial, kernels


class Engine(Shared):
    def __init__(self,lib):
        super().__init__(lib)
        tail=[ct.c_int,ct.c_int,REAL,REAL,REAL]
        self.lib.forward_batch.argtypes=[INT,INT]+tail
        self.lib.shared_forward_batch.argtypes=[INT,INT,INT]+tail

    def forward(self,X,mats,x0,arm):
        raw,ends=X
        out=np.empty((len(ends),16))
        args=(len(ends),16,mats,x0,out)
        if arm=='dense':status=self.lib.forward_batch(raw,ends,*args)
        else:status=self.lib.shared_forward_batch(*self.pack(raw,ends),*args)
        if status:raise ArithmeticError("Native forward failed")
        return out


def physical(w):
    t=np.tanh(w)
    scales=np.array([.12,.25,.04])
    return np.array([.04,-.56,.30])+scales*t,scales*(1-t*t)


def loss(logits,y):
    norm=logsumexp(logits,axis=1)
    return float(np.mean(norm-logits[np.arange(len(y)),y])),float(np.mean(logits.argmax(axis=1)==y))


def train(backend,geom,data,arm,seed):
    def sets(tag):
        x,y=data['x'+tag],data['y'+tag]
        return (x.ravel(),np.arange(1,len(x)+1,dtype='int32')*x.shape[1]),y
    tr,y=sets('train');dv,yd=sets('dev');te,yt=sets('test')
    start=time.perf_counter()
    init=initial(geom)
    vec=np.zeros(71); rng=np.random.default_rng(seed)
    vec[3:67]=rng.normal(scale=.015,size=64)
    calibrated,_=kernels(geom,physical(vec[:3])[0])
    raw=backend.forward(tr,calibrated,init,arm)
    mean=raw.mean(axis=0);scale=np.maximum(raw.std(axis=0),.01)
    m=np.zeros_like(vec);v=np.zeros_like(vec);history=[];clock=None
    for step in range(1,81):
        theta,td=physical(vec[:3]);w=vec[3:67].reshape(16,4);bias=vec[67:]
        mats,dm=kernels(geom,theta)
        raw=backend.forward(tr,mats,init,arm)
        X=(raw-mean)/scale
        logits=X@w+bias
        probs=np.exp(logits-logsumexp(logits,axis=1,keepdims=True))
        probs[np.arange(len(y)),y]-=1;probs/=len(y)
        bars=np.ascontiguousarray((probs@w.T)/scale)
        _,_,gp,_=backend.apply(*tr,mats,dm,init,bars,arm,None)
        grad=np.r_[gp*td,(X.T@probs+.005*w).ravel(),probs.sum(axis=0)]
        m=.9*m+.1*grad;v=.999*v+.001*grad**2
        vec-=.015*m/(1-.9**step)/(np.sqrt(v/(1-.999**step))+1e-8)
        if step==1 or step%5==0:
            mm,_=kernels(geom,physical(vec[:3])[0])
            feat=(backend.forward(dv,mm,init,arm)-mean)/scale
            l,acc=loss(feat@vec[3:67].reshape(16,4)+vec[67:],yd)
            elapsed=time.perf_counter()-start
            history.append(dict(step=step,nll=l,accuracy=acc,time_seconds=elapsed))
            if clock is None and acc>=.625 and l<=1.10:
                clock=dict(step=step,seconds=elapsed)
    full=time.perf_counter()-start
    mm,_=kernels(geom,physical(vec[:3])[0])
    feat=(backend.forward(te,mm,init,arm)-mean)/scale
    test_logits=feat@vec[3:67].reshape(16,4)+vec[67:]
    l,a=loss(test_logits,yt)
    return dict(arm=arm,seed=seed,total_seconds=full,threshold=clock,test_nll=l,test_accuracy=a,
                theta=physical(vec[:3])[0].tolist(),history=history,weights=vec.tolist(),
                feature_center=mean.tolist(),feature_scale=scale.tolist(),test_logits=test_logits.tolist())


def control(data):
    def feats(x):
        return np.stack([np.mean(h==s,axis=1) for h in [x,x[:,:49],x[:,49:]] for s in (1,2)],axis=1)
    x=feats(data['xtrain']); y=data['ytrain'];mean=x.mean(axis=0);sd=np.maximum(x.std(axis=0),.01)
    def design(x):return np.c_[np.ones(len(x)),(x-mean)/sd]
    x=design(x)
    def obj(vec):
        w=vec.reshape(7,4);z=x@w; p=np.exp(z-logsumexp(z,axis=1,keepdims=True))
        p[np.arange(len(y)),y]-=1
        grad=x.T@p/len(y);grad[1:]+=.005*w[1:]
        return loss(z,y)[0]+.0025*(w[1:]**2).sum(),grad.ravel()
    result=minimize(obj,np.zeros(28),jac=True,method='L-BFGS-B',options={'gtol':1e-9})
    if not result.success:raise RuntimeError(result.message)
    return {s:loss(design(feats(data['x'+s]))@result.x.reshape(7,4),data['y'+s]) for s in ['dev','test']}


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp,threadpool_limits(limits=1),np.load(HERE/'classification.npz') as data:
        lib=Path(temp)/'batch.so'
        started=time.perf_counter()
        subprocess.run(['cc','-O3','-std=c11','-fPIC','-shared',str(HERE.parent/'shared'/'batch.c'),
                        '-o',str(lib)],check=True)
        compiled=time.perf_counter()-started
        start=time.perf_counter();geom=Observer();setup=time.perf_counter()-start
        e=Engine(lib);rows=[];comp=[]
        for j,seed in enumerate([913,1709,2701]):
            arms=['dense','jump'] if j%2==0 else ['jump','dense']
            pair={arm:train(e,geom,data,arm,seed) for arm in arms};rows.extend(pair.values())
            a,b=pair['dense'],pair['jump']
            keys=['weights','test_logits','theta']
            errs={key:float(np.max(abs(np.asarray(a[key])-np.asarray(b[key])))) for key in keys}
            dev_gap=max(abs(u['nll']-v['nll']) for u,v in zip(a['history'],b['history']))
            comp.append(dict(seed=seed,max_diff=errs,max_dev_nll_delta=dev_gap,
                    fixed_training_ratio=a['total_seconds']/b['total_seconds'],
                    to_threshold_ratio=a['threshold']['seconds']/b['threshold']['seconds']
                    if a['threshold'] and b['threshold'] else None))
        print(json.dumps(dict(compiler_seconds=compiled,geometry_seconds=setup,fully_trained=rows,
                              comparisons=comp,ordinary_symbol_count_control=control(data)),indent=2))
