"""Train shared upstream log-margin gains with exact conditional or surrogate gradient."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
from zipfile import ZipFile

import numpy as np
from scipy.special import expit, log_ndtr, log_softmax, softmax
from threadpoolctl import threadpool_limits


class Adam:
    def __init__(self,weights):
        self.m=np.zeros_like(weights);self.v=np.zeros_like(weights)
    def update(self,weights,grad,t):
        self.m=.9*self.m+.1*grad
        self.v=.999*self.v+.001*grad*grad
        weights-=.003*(self.m/(1-.9**t))/(np.sqrt(self.v/(1-.999**t))+1e-8)


def initial_margins(standardized):
    batch=standardized.reshape(-1,4,4,13).transpose(0,1,3,2).reshape(-1,52,4)
    return .01+.55*expit(batch)


def group_features(margins,gains,times,need_grad=False):
    # The derivative of F with respect to a common log-margin within each group.
    s=.23;mu=.08-.02-.5*s*s
    a=mu*np.sqrt(times)/s
    z=margins[...,None]*np.exp(gains[None,:,None,None])/(s*np.sqrt(times))
    tail=np.exp(-2*a*z+log_ndtr(-z+a))
    y=np.mean(np.exp(log_ndtr(-z-a))+tail,axis=2)
    if not need_grad:return y.reshape(len(y),-1)
    dy=(-2*z*np.exp(-.5*(z+a)**2)/np.sqrt(2*np.pi)-2*a*z*tail).mean(axis=2)
    return y.reshape(len(y),-1),dy


def all_features(margins,g,times):
    return np.concatenate([group_features(margins[i:i+128],g,times) for i in range(0,len(margins),128)])


def round_values(y,bits,rng=None):
    if bits is None:return y,None
    levels=2**bits-1
    if rng is None:return np.rint(y*levels)/levels,None
    a=np.minimum(np.floor(y*levels),levels-1)
    upper=rng.uniform(size=y.shape)<(y*levels-a)
    return (a+upper)/levels,upper


def train(x,y,knots,g0,w0,b0,method,bits,seed):
    g=g0.copy();w=w0.copy();b=b0.copy()
    ag,aw,ab=Adam(g),Adam(w),Adam(b)
    rng_order=np.random.default_rng(seed);rng_q=np.random.default_rng(seed+100)
    t=0
    now=time.perf_counter()
    for epoch in range(2):
        perm=rng_order.permutation(len(y))
        for idx in np.array_split(perm,len(y)//100):
            t+=1; yy=y[idx]
            if method=="head_only":
                cont=group_features(x[idx],g,knots)
            else:
                cont,dy=group_features(x[idx],g,knots,True)
            q,upper=round_values(cont,bits,rng_q)
            logits=q@w+b; prob=softmax(logits,axis=1)
            e=prob.copy();e[np.arange(len(e)),yy]-=1
            if method!="head_only":
                if method=="conditional":
                    step=1/(2**bits-1)
                    wc=w-w.mean(axis=1,keepdims=True)
                    # For each rounded coordinate only one of its two endpoints
                    # differs from the shared sampled logits. BLAS computes
                    # both normalizer changes for all 260 coordinates at once.
                    plus=np.log1p(prob@np.expm1(step*wc).T)/step
                    minus=-np.log1p(prob@np.expm1(-step*wc).T)/step
                    local=np.where(upper,minus,plus)-wc[:,yy].T
                else:
                    local=e@w.T
                gg=(local.reshape(len(q),52,5)*dy).sum(axis=2).mean(axis=0)
                ag.update(g,gg,t)
            aw.update(w,q.T@e/len(q),t);ab.update(b,e.mean(axis=0),t)
    elapsed=time.perf_counter()-now
    return g,w,b,elapsed


def evaluate(x,y,knots,g,w,b,bits):
    raw=all_features(x,g,knots)
    def outcome(q):
        scores=q@w+b
        return int((scores.argmax(axis=1)==y).sum()),float(-log_softmax(scores,axis=1)[np.arange(len(y)),y].mean())
    deployed,_=round_values(raw,bits)
    n,loss=outcome(deployed)
    nc,closs=outcome(raw)
    stochastic=[]
    if bits is not None:
        for s in range(8):
            q,_=round_values(raw,bits,np.random.default_rng(70000+s));stochastic.append(outcome(q)[1])
    return dict(deployed_correct=n,deployed_cross_entropy=loss,float_correct=nc,float_cross_entropy=closs,
                mean_stochastic_cross_entropy=float(np.mean(stochastic)) if stochastic else closs,
                max_abs_gain=float(np.abs(g).max()))


def main():
    ap=argparse.ArgumentParser();ap.add_argument("speech_code",type=Path);ap.add_argument("archive",type=Path)
    ap.add_argument("--out",type=Path,default=Path("results.json"));ap.add_argument("--weights",type=Path,default=Path("weights.npz"))
    args=ap.parse_args();sys.path.insert(0,str(args.speech_code.resolve()))
    import speech
    import horizon_packet as packet
    if sha256((args.speech_code/"speech.py").read_bytes()).hexdigest()!="8de98a1c4faacc9bddf4f9894437e1b56c227890375cbcb762594acbb703e111":raise ValueError("source mismatch")
    if sha256(args.archive.read_bytes()).hexdigest()!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":raise ValueError("data mismatch")
    with ZipFile(args.archive) as src:
        tr,y=speech.load_utterances(src,"Train_Arabic_Digit.txt",6600)
        te,z=speech.load_utterances(src,"Test_Arabic_Digit.txt",2200)
    mean=tr.mean(axis=(0,1));std=tr.std(axis=(0,1));tr=initial_margins((tr-mean)/std);te=initial_margins((te-mean)/std)
    knots=np.geomspace(.01,1,5);query=np.exp(np.log(.01)+(np.arange(19)+.5)*np.log(100)/19)
    g0=np.zeros(52)
    with threadpool_limits(limits=1):
        start=time.perf_counter()
        old=all_features(tr,g0,query)
        w19,b0=speech.ridge(old,y)
        w0=np.einsum("jk,gjc->gkc",packet.interpolation_coefficients(query,knots),w19.reshape(52,19,10)).reshape(260,10)
        init_sec=time.perf_counter()-start
        baselines={};rows=[];weights={'train_mean':mean,'train_std':std,'init_w':w0,'init_b':b0}
        for bits in (None,2,8):
            begin=time.perf_counter()
            inp=all_features(tr,g0,knots)
            q,_=round_values(inp,bits)
            wd,bd=speech.ridge(q,y)
            took=time.perf_counter()-begin
            baselines[str(bits)]=dict(init=evaluate(te,z,knots,g0,w0,b0,bits),
                 direct_ridge=evaluate(te,z,knots,g0,wd,bd,bits),direct_full_training_seconds=took)
            weights[f'direct_{bits}_w']=wd;weights[f'direct_{bits}_b']=bd
        for seed in (801,802,803):
            arms=[("float",None),("head_only",None),("ste",2),("conditional",2),("ste",8),("conditional",8)]
            for ri in np.random.default_rng(377+seed).permutation(len(arms)):
                method,bits=arms[ri]
                g,w,b,sec=train(tr,y,knots,g0,w0,b0,method,bits,seed)
                row=dict(seed=seed,method=method,bits=bits,training_s=sec,**evaluate(te,z,knots,g,w,b,bits))
                rows.append(row)
                name=f'{method}_{bits}_{seed}'
                for tag,v in [('g',g),('w',w),('b',b)]:weights[f'{name}_{tag}']=v
                print(name,row['deployed_correct'],round(sec,3),flush=True)
    np.savez_compressed(args.weights,**weights)
    report=dict(train=6600,test=2200,epochs=2,batch=100,updates_each=132,train_earlier_representation_s=init_sec,
                json_source=sha256(Path(__file__).read_bytes()).hexdigest(),protocol=sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
                parameter_sha256=sha256(args.weights.read_bytes()).hexdigest(),baselines=baselines,rows=rows)
    args.out.write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":main()
