import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import numpy as np
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from train import Engine,Observer,initial,physical,kernels,loss


def dataset(data,s):
    xs=data['x'+s];ys=data['y'+s]
    views=[xs,xs[:,:49],xs[:,49:]]
    lengths=np.concatenate([np.full(len(xs),group.shape[1],dtype=np.int32) for group in views])
    return (np.concatenate([g.ravel() for g in views]),np.cumsum(lengths,dtype=np.int32)),ys


def design(backend,seq,mats,init,arm):
    tab=backend.forward(seq,mats,init,arm)
    return tab.reshape(3,-1,16).transpose(1,0,2).reshape(-1,48)


def run(backend,geom,data,arm,seed):
    tr,y=dataset(data,'train');dv,yd=dataset(data,'dev');te,yt=dataset(data,'test')
    start=time.perf_counter();init=initial(geom);p=np.zeros(199);rng=np.random.default_rng(seed)
    p[3:195]=rng.normal(scale=.015,size=192)
    def weights():return p[3:195].reshape(48,4),p[195:]
    M,_=kernels(geom,physical(p[:3])[0])
    F=design(backend,tr,M,init,arm);mean=F.mean(axis=0);sd=np.maximum(F.std(axis=0),.01)
    def features(seq,M):
        return 2*np.tanh((design(backend,seq,M,init,arm)-mean)/(2*sd))
    m=np.zeros_like(p);v=np.zeros_like(p);hist=[];target=None
    for step in range(1,81):
        theta,td=physical(p[:3]);M,dm=kernels(geom,theta);w,b=weights();X=features(tr,M)
        z=X@w+b;prob=np.exp(z-logsumexp(z,axis=1,keepdims=True))
        prob[np.arange(len(y)),y]-=1;prob/=len(y)
        bars=(prob@w.T)*(1-(X/2)**2)/sd
        bars=np.ascontiguousarray(bars.reshape(len(y),3,16).transpose(1,0,2).reshape(-1,16))
        _,_,gp,_=backend.apply(*tr,M,dm,init,bars,arm,None)
        grad=np.r_[gp*td,(X.T@prob+.05*w).ravel(),prob.sum(axis=0)]
        m=.9*m+.1*grad;v=.999*v+.001*grad**2
        p-=.01*m/(1-.9**step)/(np.sqrt(v/(1-.999**step))+1e-8)
        if step==1 or step%5==0:
            M,_=kernels(geom,physical(p[:3])[0]);w,b=weights()
            l,acc=loss(features(dv,M)@w+b,yd)
            elapsed=time.perf_counter()-start
            hist.append(dict(step=step,seconds=elapsed,nll=l,accuracy=acc))
            if target is None and l<=1.10 and acc>=.625:
                target=dict(step=step,seconds=elapsed)
    full=time.perf_counter()-start
    M,_=kernels(geom,physical(p[:3])[0]);w,b=weights()
    z=features(te,M)@w+b; l,acc=loss(z,yt)
    return dict(arm=arm,seed=seed,full_seconds=full,threshold=target,test_nll=l,
                test_accuracy=acc,weights=p.tolist(),mean=mean.tolist(),scale=sd.tolist(),
                theta=physical(p[:3])[0].tolist(),test_logits=z.tolist(),history=hist)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp,threadpool_limits(limits=1),np.load(HERE.parent/'classification.npz') as data:
        lib=Path(temp)/'kernel.so'
        subprocess.run(['cc','-O3','-std=c11','-fPIC','-shared',str(HERE.parent.parent/'shared'/'batch.c'),
                        '-o',str(lib)],check=True)
        e=Engine(lib);model=Observer();out=[];pairs=[]
        for j,seed in enumerate([913,1709,2701]):
            arms=['dense','jump'] if j%2==0 else ['jump','dense']
            r={arm:run(e,model,data,arm,seed) for arm in arms}
            out.extend(r.values());a=r['dense'];b=r['jump']
            err=max(abs(np.array(a['weights'])-b['weights']))
            pairs.append(dict(seed=seed,weights_max_abs=err,
                              logits_max_abs=float(np.max(abs(np.array(a['test_logits'])-b['test_logits']))),
                              full_ratio=a['full_seconds']/b['full_seconds'],
                              target_ratio=a['threshold']['seconds']/b['threshold']['seconds']
                                if a['threshold'] and b['threshold'] else None))
        print(json.dumps(dict(pairs=pairs,models=out),indent=2))
