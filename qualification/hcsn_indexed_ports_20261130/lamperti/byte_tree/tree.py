"""Fit a next-byte conditional count table and exactly compile it into an eight-layer boundary tree."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.integrate import cumulative_simpson
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.special import ndtr


PANEL_SHA='1f3558f6c932f33fab84016e6ddfbcc50380f04196445464d77550462024ee3b'
PRICE_SHA='c5d1dc823f4c084753be929caa5dc64f4646b500a32fd41aa1b86204a6eb7471'
ALPHAS=(1,4,16,64,256)


def read(path,expected):
    data=path.read_bytes()
    assert hashlib.sha256(data).hexdigest()==expected
    return data


def suffixes(rows,order):
    # A negative sentinel always uses the fallback context for short initial prefixes.
    result=np.full((len(rows),16),-1,dtype=np.int64)
    for end in range(order-1,16):
        key=np.zeros(len(rows),dtype=np.int64)
        for j in range(end-order+1,end+1):
            key=256*key+rows[:,j]
        result[:,end]=key
    return result.ravel()


def dictionary(keys):
    freq=Counter(int(k) for k in keys if k>=0)
    return [k for k,n in sorted(freq.items(),key=lambda row:(-row[1],row[0]))[:63]]


def lookup(keys,names):
    cats={k:i+1 for i,k in enumerate(names)}
    return np.fromiter((cats.get(int(k),0) for k in keys),dtype=np.int64,count=len(keys))


def counts(index,target):
    return np.bincount(256*index+target,minlength=64*256).reshape(64,256)


def regularize(c,alpha):
    global_rate=(.5+c.sum(0))/(.5*256+c.sum())
    return (c+alpha*global_rate)/(c.sum(1,keepdims=True)+alpha)


def logloss(p,index,y):
    return float(-np.log2(p[index,y]).mean())


def split(p):
    masses=np.zeros((64,512));masses[:,256:]=p
    for depth in range(7,-1,-1):
        start=2**depth
        masses[:,start:2*start]=masses[:,2*start:4*start:2]+masses[:,2*start+1:4*start:2]
    return masses[:,2:512:2]/masses[:,1:256]


def decode(left):
    mass=np.ones((64,512))
    for depth in range(8):
        a=2**depth
        parent=mass[:,a:2*a];q=left[:,a-1:2*a-1]
        mass[:,2*a:4*a:2]=parent*q
        mass[:,2*a+1:4*a:2]=parent*(1-q)
    return mass[:,256:]


class Port:
    def __init__(self,table):
        grid=np.linspace(0,2,32769)
        slope=table['equity_slope'] if 'equity_slope' in table else table['slope']
        equity=CubicHermiteSpline(table['knots'],table['equity'],slope)(grid)
        if 'credit' in table:
            put=CubicHermiteSpline(table['knots'],table['credit'],table['credit_slope'])(grid)
        else:
            put=(1+grid)**(-table['gamma'])/table['gamma']
        v=.22**2+4*(.025*equity+.018*put)
        self.distance=PchipInterpolator(grid,cumulative_simpson(1/np.sqrt(v),x=grid,initial=0))
        f=self.prob(1/(1+grid))
        self.walls=PchipInterpolator(f[::-1],(1/(1+grid))[::-1],extrapolate=False)
        self.domain=(float(f[-1]),float(f[0]))

    def prob(self,boundary):
        x=1/boundary-1
        z=self.distance(x)
        mu=-.25;t=.16;s=np.sqrt(t)
        return ndtr((-z-mu*t)/s)+np.exp(-2*mu*z)*ndtr((mu*t-z)/s)


def quantize(b,bits):
    lower,upper=1/3,1.
    bins=2**bits
    code=np.minimum(bins-1,np.floor((b-lower)/(upper-lower)*bins))
    return lower+(code+.5)*(upper-lower)/bins


def main(panel,prices,out,stage):
    out.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter();read(panel,PANEL_SHA);read(prices,PRICE_SHA)
    data=np.load(panel)
    train=data['train'];y=train[:,1:].ravel().astype(np.int64)
    hold=data['validation' if stage=='fit' else 'test'];hy=hold[:,1:].ravel().astype(np.int64)
    load_s=time.perf_counter()-start
    if stage=='fit':
        scores=[];timings={}
        for k in (1,2,3):
            now=time.perf_counter()
            sx=suffixes(train,k);names=dictionary(sx);idx=lookup(sx,names)
            c=counts(idx,y);vi=lookup(suffixes(hold,k),names)
            timings[str(k)]=time.perf_counter()-now
            for alpha in ALPHAS:
                p=regularize(c,alpha)
                scores.append(dict(order=k,alpha=alpha,bpb=logloss(p,vi,hy)))
        best=min(scores,key=lambda row:row['bpb'])
        selection=dict(best=best,all=scores,read_seconds=load_s,prep_seconds=timings,
                       total_fit_selection_seconds=time.perf_counter()-start,panel_sha256=PANEL_SHA,price_sha256=PRICE_SHA)
        (out/'selection.json').write_text(json.dumps(selection,indent=2)+'\n')
        print(json.dumps(best))
        return
    dev=(out/'selection.json').read_bytes()
    best=json.loads(dev)['best'];k=best['order'];alpha=best['alpha']
    now=time.perf_counter()
    keys=suffixes(train,k);names=dictionary(keys);idx=lookup(keys,names)
    c=counts(idx,y);p=regularize(c,alpha)
    count_s=time.perf_counter()-now
    assert np.array_equal(c,counts(idx[:len(idx)//2],y[:len(y)//2])+counts(idx[len(idx)//2:],y[len(y)//2:]))
    vi=lookup(suffixes(hold,k),names)
    now=time.perf_counter();port=Port(json.loads(prices.read_bytes()));prep_s=time.perf_counter()-now
    now=time.perf_counter();q=split(p);b=port.walls(q)
    if np.any(~np.isfinite(b)):raise ValueError(('unreachable split',q.min(),q.max(),port.domain))
    compile_s=time.perf_counter()-now
    stats={};row_loss={}
    row_loss['ordinary']=-np.log2(p[vi,hy]).reshape(-1,16).mean(1)
    for bits in [None,6,8,12]:
        now=time.perf_counter();wire=b if bits is None else quantize(b,bits)
        qq=port.prob(wire);leaf=decode(qq)
        elapsed=time.perf_counter()-now
        assert np.allclose(leaf.sum(1),1,rtol=0,atol=2.e-15)
        key='float64' if bits is None else str(bits)
        row_loss[key]=-np.log2(leaf[vi,hy]).reshape(-1,16).mean(1)
        stats[key]=dict(test_bpb=float(row_loss[key].mean()),max_leaf_error=float(np.max(abs(leaf-p))),
                        max_split_error=float(np.max(abs(q-qq))),max_normalization_error=float(np.max(abs(leaf.sum(1)-1))),
                        forward_all_16320_ports_and_decode_seconds=elapsed,unchanged_next_byte_argmax=float(np.mean(p[vi].argmax(1)==leaf[vi].argmax(1))))
    rng=np.random.default_rng(81306)
    draws=rng.integers(0,len(hold),size=(5000,len(hold)))
    for key in stats:
        delta=row_loss[key]-row_loss['ordinary']
        stats[key]['paired_delta_bpb']=float(delta.mean())
        stats[key]['paired_95']=np.quantile(delta[draws].mean(1),[.025,.975]).tolist()
    np.savez_compressed(out/'compiled.npz',boundaries=b,context_names=np.array(names,dtype=np.int32),counts=c.astype(np.int32))
    result=dict(best=best,train_unique_targets=len(y),test_targets=len(hy),ordinary_bpb=float(row_loss['ordinary'].mean()),
             all=stats,wall_range=[float(b.min()),float(b.max())],split_range=[float(q.min()),float(q.max())],reachable=port.domain,
             load_s=load_s,counts_seconds=count_s,finance_table_seconds=prep_s,compile_seconds=compile_s,
             wall_bytes=b.nbytes,context_keys=len(names),selection_sha256=hashlib.sha256(dev).hexdigest(),
             compiled_sha256=hashlib.sha256((out/'compiled.npz').read_bytes()).hexdigest())
    (out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('panel',type=Path);ap.add_argument('prices',type=Path);ap.add_argument('out',type=Path);ap.add_argument('stage',choices=['fit','test'])
    main(**vars(ap.parse_args()))
