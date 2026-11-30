"""Matrix-chain sensitivity and terminal-word retention over repeated event blocks."""
import argparse
import io
import json
import time
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from har import PriceTable, event, fit, moments, signals, soft_distances
from reversible import Wire
from rounding import bfloat_prob

DEPTH=(0,1,2,4,8,16,32)


def block(wire,x,derivative):
    p,v=wire.forward(x)
    nxt=.04+.72*p
    if not derivative:
        return nxt,None
    m=np.expm1(v)
    assert np.all((m>0)&(m<1.8))
    z=wire.z(m)+wire.repeats*wire.reset
    _,dp=event(z,wire.active)
    k=np.clip(np.searchsorted(wire.table.grid,m,side='right')-1,0,len(wire.coord)-2)
    dz=(wire.coord[k+1]-wire.coord[k])/(wire.table.grid[k+1]-wire.table.grid[k])
    ring=np.broadcast_to(np.roll(np.eye(4),1,axis=1),(*x.shape[:-1],4,4)).copy()
    idx=np.arange(4)
    ring[...,idx,idx]-=wire.dg(np.log1p(x))
    return nxt,.72*(dp*dz*(1+m))[...,None]*ring/(1+x[...,None,:])


def assess(tr,te,reference,chain,yt,ye,t):
    tr=tr.reshape(len(tr),-1);te=te.reshape(len(te),-1)
    mu,sd,w,b=fit(tr,yt)
    logits=(te-mu)/sd@w+b
    sv=np.linalg.svd(chain,compute_uv=False)
    f=np.linalg.svd(te-te.mean(0),compute_uv=False)**2
    f=f/f.sum() if f.sum() else f
    count=lambda arr:len(np.unique(arr,axis=0))
    return dict(held_accuracy=float(np.mean(logits.argmax(1)==ye)),mean_coordinate_std=float(te.std(0).mean()),
                effective_rank=float(np.exp(-np.sum(f*np.log(np.maximum(f,1e-300))))) if f.sum() else 0,
                unique_fp64=count(te),unique_fp32=count(te.astype(np.float32)),unique_bf16=count(bfloat_prob(te)),
                input_mean_abs_displacement=float(np.mean(abs(te-reference.reshape(len(te),-1)))),
                min_singular=float(sv[...,-1].min()),median_min_singular=float(np.median(sv[...,-1])),
                max_singular=float(sv[...,0].max()),median_max_singular=float(np.median(sv[...,0])),
                propagation_and_chain_seconds=t)


def run(mode,target,wire,x,y):
    tr,te=x[0].copy(),x[1].copy()
    chain=np.broadcast_to(np.eye(4),(*te.shape[:-1],4,4)).copy()
    out={};t=0
    for d in range(target+1):
        if d in DEPTH and (mode!='scaled' or d==target):
            out[d]=assess(tr,te,x[1],chain,*y,t)
        if d==target:
            break
        gain={'direct':1.,'residual':.1,'scaled':1/(30*max(1,target))}[mode]
        start=time.perf_counter()
        p,_=block(wire,tr,False)
        tr=(1-gain)*tr+gain*p
        p,local=block(wire,te,True)
        te=(1-gain)*te+gain*p
        chain=((1-gain)*np.eye(4)+gain*local)@chain
        t+=time.perf_counter()-start
    return out


def main():
    ap=argparse.ArgumentParser()
    for k in ('archive','table','out'): ap.add_argument(k,type=Path)
    a=ap.parse_args()
    with ZipFile(a.archive) as outer:
        with ZipFile(io.BytesIO(outer.read('UCI HAR Dataset.zip'))) as inner:
            panels=[signals(inner,k) for k in ('train','test')]
    raw,subjects,y,index=list(zip(*panels));mu,sd=moments(raw[0])
    x=[soft_distances(v,mu,sd) for v in raw]
    wire=Wire(PriceTable(a.table.read_bytes()),True)
    # Independent Jacobian directional difference on held, interior, non-knot coordinates.
    rng=np.random.default_rng(2047);direction=rng.normal(size=(5,18,4))
    example=x[1][:5];eps=1e-7;_,J=block(wire,example,True)
    fd=(block(wire,example+eps*direction,False)[0]-block(wire,example-eps*direction,False)[0])/(2*eps)
    directional_err=np.max(abs(fd-(J@direction[...,None])[...,0]))
    assert directional_err<3e-5
    out={k:run(k,max(DEPTH),wire,x,y) for k in ('direct','residual')}
    out['scaled']={d:run('scaled',d,wire,x,y)[d] for d in DEPTH}
    crit={k:min(r['median_min_singular'] for r in arm.values())>=1e-4 and arm[32]['unique_fp32']>=.99*len(y[1]) for k,arm in out.items()}
    assert all(r['min_singular']>=.5 and r['max_singular']<=np.exp(.5) for r in out['scaled'].values())
    res=dict(input_directional_derivative_max_error=float(directional_err),rows=out,depth_pass=crit)
    a.out.write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
