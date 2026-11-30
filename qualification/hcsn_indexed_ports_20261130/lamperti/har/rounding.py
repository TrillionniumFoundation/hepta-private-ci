"""Whole-encoder sensitivity, known-precision rounded packets and full-price collision."""
import argparse
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from scipy.optimize import brentq
from scipy.stats import invgauss
from har import PriceTable, event, fit, moments, signals, soft_distances
from reversible import Wire


def check_full_price(cell):
    low,high=np.log1p([.04,.76])
    def g(u):
        z=cell.coordinate(np.expm1(u))
        return np.log(.65+.7*invgauss.cdf(.8,1/(.25*z),scale=z*z))
    def h(u):
        return u+g(u)
    # Fix an interior witness with h below both endpoints, and use continuity twice.
    mid=np.log1p(.46)
    heights=[h(low),h(mid),h(high)]
    assert min(heights[0],heights[2])>heights[1]+.001
    level=(heights[1]+min(heights[0],heights[2]))/2
    u1=brentq(lambda u:h(u)-level,low,mid,xtol=1e-15)
    u2=brentq(lambda u:h(u)-level,mid,high,xtol=1e-15)
    rows=np.array([[u1,u2,u1,u2],[u2,u1,u2,u1]])
    margins=[np.expm1(np.roll(row,-1)-[g(t) for t in row]) for row in rows]
    output=np.array([[cell.count(float(m),.2,.08,t,n)[0] for m,n,t in zip(row,[1,1,2,3],[.5,1.2,1.5,2.4])] for row in margins])
    return dict(h_at_low_mid_high=heights,intermediate_level=float(level),margins=np.expm1(rows).tolist(),
                output=output.tolist(),maximum_output_difference=float(np.max(abs(output[0]-output[1]))))


def bfloat_prob(p):
    bits=p.astype(np.float32).view(np.uint32)
    return ((bits+np.uint32(0x7fff)+((bits>>16)&1)) & np.uint32(0xffff0000)).view(np.float32).astype(float)


def geometry(wire,x):
    u=np.log1p(x)
    p,v=wire.forward(x)
    m=np.clip(np.expm1(v),0,1.8)
    z=wire.z(m)+wire.repeats*wire.reset
    dd=event(z,wire.active)[1]
    idx=np.clip(np.searchsorted(wire.table.grid,m,side='right')-1,0,len(wire.coord)-2)
    dz=(wire.coord[idx+1]-wire.coord[idx])/(wire.table.grid[idx+1]-wire.table.grid[idx])
    out=dd*dz*(1+m)
    ring=np.broadcast_to(np.roll(np.eye(4),1,axis=1),(*x.shape[:-1],4,4)).copy()
    j=np.arange(4);ring[...,j,j]-=wire.dg(u)
    J=out[...,None]*ring/(1+x[...,None,:])
    active=np.all((v>0)&(np.expm1(v)<1.8),axis=-1)
    sing=np.linalg.svd(J[active],compute_uv=False)
    values=sing[:,0]/sing[:,-1]
    return dict(active=int(active.sum()),at_wall=int(np.sum(~active)),active_condition_quantiles=np.quantile(values,[0,.5,.95,.99,1]).tolist(),
                active_min_singular=float(sing[:,-1].min()),active_max_singular=float(sing[:,0].max()))


def main():
    ap=argparse.ArgumentParser()
    for n in ('archive','table','cell_dir','pricer','out'):ap.add_argument(n,type=Path)
    a=ap.parse_args();sys.path.insert(0,str(a.cell_dir))
    from rollover_cell import RolloverCell,load_pricer
    with ZipFile(a.archive) as outer:
        with ZipFile(io.BytesIO(outer.read('UCI HAR Dataset.zip'))) as d:
            panels=[signals(d,split) for split in ('train','test')]
    raw,sub,y,ix=list(zip(*panels))
    mu,sd=moments(raw[0]);x=soft_distances(raw[1],mu,sd)
    zstat=[np.clip((f-mu)/sd,-8,8).reshape(len(f),-1) for f in raw]
    mu2,sd2,w,b=fit(zstat[0],y[0])
    scores=lambda f:(f-mu2)/sd2@w+b
    baseline=scores(zstat[1]).argmax(1)
    table=PriceTable(a.table.read_bytes());stable=Wire(table,True)
    lo,hi=.04+.72/(1+np.exp(8)),.04+.72/(1+np.exp(-8))
    p=stable.forward(x)[0]
    output={}
    for label,rounded in [('float64',p),('float32',p.astype(np.float32).astype(float)),
                          ('float16',p.astype(np.float16).astype(float)),('bfloat16',bfloat_prob(p))]:
        r,it=stable.inverse(rounded)
        margin_error=np.abs(r-x)
        clipped=np.clip(r,lo,hi)
        f=np.log((clipped-.04)/(.76-clipped)).reshape(len(clipped),-1)
        ans=scores(f).argmax(1)
        output[label]=dict(margin_abs_error_quantiles=np.quantile(margin_error,[0,.5,.95,.99,1]).tolist(),
                           decoded_outside_admissible=int(((r<lo-1e-12)|(r>hi+1e-12)).sum()),
                           test_accuracy=float(np.mean(ans==y[1])),decisions_different=int(np.sum(ans!=baseline)),
                           rounded_min=float(rounded.min()),rounded_max=float(rounded.max()),inverse_steps=it)
    result=dict(original_whole=geometry(Wire(table,False),x),stable_whole=geometry(stable,x),quantized=output,
                full_scalar_collision=check_full_price(RolloverCell(load_pricer(a.pricer))))
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
