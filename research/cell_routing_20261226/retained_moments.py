"""Refit of centered, normalized affine readouts from retained summaries only."""
from dataclasses import dataclass
from functools import reduce
from pathlib import Path
import sys

import torch

import matched_content as mc
from matched_readout import jt, need, inputs, package, SIZES, LAMBDA

PLAN = "e03e15cc6b9692349702c12bba2cf3e75dfb6d5b"
DIM = 116


@dataclass(frozen=True)
class Moments:
    n: int
    mu: torch.Tensor
    scatter: torch.Tensor


def summarize(rows):
    u = rows.reshape(len(rows), DIM)
    need(len(rows)>0 and bool(torch.isfinite(u).all()), "rows")
    mu = u.mean(0)
    v = u-mu
    return Moments(len(rows),mu,v.T@v)


def merge(x,y):
    n = x.n+y.n
    d = y.mu-x.mu
    m = x.mu+d*(y.n/n)
    c = x.scatter+y.scatter+torch.outer(d,d)*(x.n*y.n/n)
    return Moments(n,m,c)


def join(blocks):
    need(len(blocks)>0, "cannot fit empty partition")
    if len(blocks)==1:
        return blocks[0]
    half = len(blocks)//2
    return merge(join(blocks[:half]),join(blocks[half:]))


def normalized(stat,scheme):
    need(scheme in ("column","language"), "scheme")
    mu = stat.mu.reshape(1,4,29)
    variance = (stat.scatter.diagonal()/stat.n).reshape(1,4,29)
    if scheme=="language":
        variance = variance.mean(-1,keepdim=True)
    scale = variance.sqrt()
    scale = torch.where(scale==0,1.,scale)
    need(bool(torch.isfinite(scale).all() and (scale>0).all()),"scale")
    flat = scale.expand_as(mu).flatten()
    return mu,scale,(stat.scatter/flat[:,None])/flat[None,:]


def fit(stat,scheme):
    mu,scale,g = normalized(stat,scheme)
    # All languages are centered on the same retained IDs. The bias has
    # vanishing optimal coefficient, including under the ridge penalty.
    xy = g.view(4,29,DIM)
    xx = torch.stack([xy[j,:,29*j:29*j+29] for j in range(4)])
    xx.diagonal(dim1=1,dim2=2).add_(stat.n*LAMBDA)
    w = torch.linalg.solve(xx,xy)
    r = float((xx.bmm(w)-xy).abs().max())/stat.n
    w = torch.cat([w,w[:,:1]*0],1)
    return mu,scale,w,r


def reference(rows,scales):
    mu,scale = scales
    z = (rows-mu)/scale
    return mu,scale,mc.pair_fit(z,z)


def predict(a,z,mask):
    mu,scale,w = a
    return (mc.linear((z-mu)/scale,w,mask)*scale+mu)[~mask]


def maximum(a,b):
    return float((a-b).abs().max())


def compare(baseline,aggregate,z,mask,target):
    mu,scale,w,r = aggregate
    delta = predict((mu,scale,w),z,mask)-target
    return dict(center=maximum(mu,baseline[0]),scale=maximum(scale,baseline[1]),
                weight=maximum(w,baseline[2]),residual=r,prediction=float(delta.abs().max()),
                beyond=int((delta.abs()>1e-8).sum()))


@torch.no_grad()
def run(path):
    need(jt.digest(mc.__file__)=="ec840636a6a0da07acf1ce9462d8357243b27b27d713e4ab854e694a27cc1b21","source")
    groups,meta = inputs(path)
    all_rows = groups[0][:,:,:-1]
    z = torch.cat(groups[1:],0)[:,:,:-1]
    mask = jt.expand(z,(1,2,3))[1]
    output = []
    layout = []
    try:
        join([])
    except (RuntimeError,AssertionError,ValueError) as exc:
        need("cannot fit empty partition" in str(exc),"empty error")
    else:
        raise RuntimeError("accepted empty training set")
    for n in SIZES:
        strided = all_rows[:n]
        rows = strided.contiguous()
        index = torch.arange(n)%4
        shards = [summarize(rows[index==i]) for i in range(4)]
        for keep in range(1,16):
            retained = rows[((1<<index)&keep)!=0]
            pieces = [v for i,v in enumerate(shards) if keep&(1<<i)]
            methods = dict(tree=join(pieces),reverse=join(pieces[::-1]),
                           stream=reduce(merge,pieces))
            need(all(t.n==len(retained) for t in methods.values()),"size")
            for scheme in ("language","column"):
                cleaned = reference(retained,mc.constants(retained,scheme))
                original = reference(retained,mc.constants(rows,scheme))
                target = predict(cleaned,z,mask)
                stale = (predict(original,z,mask)-target).abs()
                need(target.numel()==256*28*29,"probe count")
                if keep==15:
                    need(torch.equal(retained,strided) and torch.equal(rows,strided),"same values")
                    legacy = reference(retained,mc.constants(strided,scheme))
                    legacy_gap = maximum(predict(legacy,z,mask),target)
                    print("unpacked",n,scheme,legacy_gap,"packed",float(stale.max()),flush=True)
                    layout.append(dict(n=n,scheme=scheme,old_gap=legacy_gap,new_gap=float(stale.max()),
                                       old_stride=list(strided.stride()),new_stride=list(rows.stride())))
                    need(float(stale.max())==0,"untouched")
                checks = {k:compare(cleaned,fit(s,scheme),z,mask,target) for k,s in methods.items()}
                row = dict(n=n,keep=keep,scheme=scheme,retained=len(retained),
                           hidden=target.numel(),stale_count=int((stale>1e-10).sum()),
                           stale_max=float(stale.max()),orders=checks)
                output.append(row)
        print(n,"done",flush=True)
    return dict(layout=layout,source=jt.digest(__file__),plan=PLAN,meta=meta,rows=output,
                torch=torch.__version__,empty_rejected=True,active=False,settlement=False)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    p,out = map(Path,sys.argv[1:])
    result = run(p)
    with out.open("xb") as f:
        f.write(package(result))
