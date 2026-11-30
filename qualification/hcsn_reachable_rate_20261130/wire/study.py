"""Independent CPU replay of three pinned two-layer HCSN encoders under a fixed-rate interlayer wire."""
import argparse
import hashlib
import itertools
import json
import math
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.special import logsumexp, ndtr

from codec import transmit

GAIN = 0.2935240822179327   # Exact #7284 Table I principal-family log wall gain.
SEEDS = (71, 137, 263)
PARENT = {'71':'5106b67de5d8218683892993135ab56927313723daf77bcb6c0670e2177277d3',
          '137':'710f3a5be3aca5538cc1dd15047f9269e9e28919871c2dbe1c681e5b20c85f2c',
          '263':'892b952a8b6efc7efc2bee74128138717eb40bb88c023d8987522df7bedf7044'}
IDS = {71:'8e0943d1efcbaed6a2b17e29df0cfe391eff12a7e9b99a27e6abdc325cf2b438',
       137:'b27fbd94c0358af2f16e697445fa93a27c56ea3979d699083c8314dc8f8fdc92',
       263:'b1040ef6d5e419dd87b7c9d07e6623e2a27a62d5c5dd771603f11f810b2b1695'}
CORPUS = '3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d'
PROTOCOL = '530a74067582826d0b6d3aa4dbc3599890a81550b043cb8775958771b0085ee5'
RIDGE = .001

def checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Identity mismatch for {path.name}')
    return path

def speech(path):
    checked(path, CORPUS)
    with zipfile.ZipFile(path) as z:
        parts = []
        for base, n in [('Train',6600), ('Test',2200)]:
            name, = [p for p in z.namelist() if Path(p).name == base + '_Arabic_Digit.txt']
            data, frames = [], []
            for line in z.read(name).splitlines()+[b'']:
                if line.strip():
                    frames.append([float(i) for i in line.split()])
                elif frames:
                    segment = np.asarray(frames)
                    t = np.linspace(0,len(segment)-1,8)
                    a = t.astype(int)
                    u = (t-a)[:,None]
                    data.append((1-u)*segment[a]+u*segment[np.minimum(a+1,len(segment)-1)])
                    frames = []
            assert len(data)==n and np.shape(data)==(n,8,13)
            parts.append(np.asarray(data))
    mean = parts[0].mean((0,1)); sd = np.maximum(parts[0].std((0,1)),1e-6)
    return [((d-mean)/sd).astype(np.float32).astype(float) for d in parts]

def read_weights(path, seed):
    # Only little-endian raw buffers from these exact hash-checked archives are decoded.
    checked(path,PARENT[str(seed)])
    with zipfile.ZipFile(path) as z:
        assert z.read('original/byteorder')==b'little'
        def array(index, shape):
            return np.frombuffer(z.read(f'original/data/{index}'),'<f4').astype(float).reshape(shape)
        cells=[]
        for j, width in enumerate([13,6]):
            dims=[(6,), (6,2), (4,), (3,), (4,), (2,4), (2,4), (6,width), (6,), (6,6)]
            cells.append([array(10*j+k,s) for k,s in enumerate(dims)])
        return cells, array(20,(10,24)), array(21,(10,))

def trajectory(x, cell, gain):
    feedback, force, grid, cuts, reset, equity, loss, wi, bias, wr = cell
    live = np.broadcast_to(reset,(len(x),6,4))
    wall = np.zeros((len(x),6)); fired = np.zeros_like(wall)
    e = np.full_like(wall,reset@equity.mean(0)); p = np.full_like(wall,reset@loss.mean(0))
    gains=np.logaddexp(0,force); trajectory=[]
    for frame in x.transpose(1,0,2):
        signal=np.tanh(frame@wi.T+bias+wall@wr.T+feedback*fired)
        mark=np.log1p(gain*signal)
        center=np.divide(live@grid,live.sum(-1),out=np.full_like(wall,.30),where=live.sum(-1)>0)
        drift=(.08-.02-.23**2/2 - .7*signal + gains[:,0]*np.tanh(np.maximum(e,0)/20)*(.30-center)
               -gains[:,1]*np.tanh(np.maximum(p,0)/20) + (wall-mark)/.25)
        transition, hits = kernel(grid,cuts,drift)
        post=(live[...,None]*transition).sum(-2)+fired[...,None]*reset
        fired=(live*hits).sum(-1)
        assert abs((post.sum(-1)+fired)-1).max()<2e-11
        live=post; wall=mark; frac=.5*(signal[...,None]+1)
        e=(live*(equity[0]+frac*(equity[1]-equity[0]))).sum(-1)
        p=(live*(loss[0]+frac*(loss[1]-loss[0]))).sum(-1)
        trajectory.append(np.concatenate([wall,fired,e/20,p/20],axis=1))
    return np.stack(trajectory,axis=1)

def kernel(grid, cuts, drift):
    mu=drift[...,None]; dt=.25; vol=.23; scale=vol*math.sqrt(dt)
    bounds=np.r_[0,cuts,np.inf]
    def bins(z):
        left=(bounds[:-1]-z[...,None])/scale
        right=(bounds[1:]-z[...,None])/scale
        return np.where(left>0,ndtr(-left)-ndtr(-right),ndtr(right)-ndtr(left))
    tilt=np.exp(-2*mu*grid/vol**2)
    survive=bins(grid+mu*dt)-tilt[...,None]*bins(-grid+mu*dt)
    hit=ndtr((-grid-mu*dt)/scale)+tilt*ndtr((-grid+mu*dt)/scale)
    return np.maximum(0,survive), np.clip(hit,0,1)

def fit(x, labels):
    mean=x.mean(0); scale=x.std(0).clip(1e-6)
    design=np.column_stack(((x-mean)/scale,np.ones(len(x))))
    gram=design.T@design/len(x)+np.diag([RIDGE]*(x.shape[1])+[0])
    w=np.linalg.solve(gram,design.T@np.eye(10)[labels]/len(x))
    return dict(mean=mean,scale=scale,weight=w)

def scores(x,h):
    return ((x-h['mean'])/h['scale'])@h['weight'][:-1]+h['weight'][-1]

def summarize(z,y):
    return {'accuracy':float((z.argmax(1)==y).mean()),'nll':float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))}

def run(args):
    checked(Path(__file__).with_name('PROTOCOL.md'),PROTOCOL)
    train,held=speech(args.corpus)
    y=np.repeat(np.arange(10),220)
    result={}
    for seed in SEEDS:
        path=args.parents/f'hcsn-uci-speech-{seed}'/'speech-result'
        original,w,bias=read_weights(path/'original.pt',seed)
        ids=np.load(checked(path/'training_ids.npy',IDS[seed])).flatten()
        unique,back=np.unique(ids,return_inverse=True)
        x=np.concatenate([train[unique],held]); n=len(unique)
        prior=args.streams/f'hcsn-uci-stream-{seed}'/'stream-result'
        with np.load(prior/'trained_boundary_all.npz') as h:
            dense_head={k:h[k].copy() for k in h}
        true_wire=trajectory(x,original[0],args.gain)[:,:,:6]
        results={}; preds={}; reference=None
        for method,bits in [('full',0)]+list(itertools.product(('dense','top2','cyclic'),(12,24,48))):
            tick=time.perf_counter()
            received=transmit(true_wire,method,bits,args.gain)
            terminal=trajectory(received,original[1],args.gain)
            hist=terminal[:,:,:6].reshape(len(x),-1)
            newhead=fit(hist[:n][back],ids//660)
            neural=terminal[n:,-1]@w.T+bias
            transferred=scores(hist[n:],dense_head)
            adapted=scores(hist[n:],newhead)
            logits={'neural':neural,'transferred':transferred,'adapted':adapted}
            if method=='full':
                reference={k:v.argmax(1) for k,v in logits.items()}
                errors={}
                for kind,p,z in [('neural',path/'original_held.npz',neural),('transferred',prior/'trained_boundary_all_held.npz',transferred)]:
                    with np.load(p) as observed:
                        assert np.array_equal(observed['label'],y)
                        err=np.max(abs(observed['logits']-z))
                        diff=np.count_nonzero(np.argmax(observed['logits'],axis=1)!=np.argmax(z,axis=1))
                        errors[kind]={'max_logit_error':float(err),'changed_predictions':int(diff)}
                        assert err<.002 and diff==0,(seed,kind,err,diff)
            name=f'{method}-{bits}'
            rms=float(np.sqrt(np.mean((true_wire[n:]-received[n:])**2)))
            results[name]={'wire_rmse':rms,'seconds':time.perf_counter()-tick,
                'metrics':{k:{**summarize(v,y),'changed_from_full':int(np.count_nonzero(reference[k]!=v.argmax(1)))} for k,v in logits.items()}}
            for k,v in logits.items():
                preds[name+'-'+k]=v.argmax(1).astype(np.uint8)
        np.savez_compressed(args.out/f'predictions-{seed}.npz',label=y.astype(np.uint8),**preds)
        result[str(seed)]={'archive_validation':errors,'arms':results}
        print(seed,[(a,round(k['metrics']['adapted']['accuracy'],4)) for a,k in results.items()],flush=True)
    (args.out/'results.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('corpus','parents','streams','out'):
        parser.add_argument('--'+arg,required=True,type=Path)
    parser.add_argument('--gain',type=float,default=GAIN)
    args=parser.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    run(args)
